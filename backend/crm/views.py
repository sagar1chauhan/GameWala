from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from audit.service import audit_log
from core.india import normalize_phone
from core.permissions import IsStaffUser
from core.serializers import GWSerializer
from core.viewsets import GWModelViewSet

from .models import FollowUp, Lead, LeadActivity, Tag
from .segments import SEGMENTS, segment_queryset


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = "__all__"


class LeadSerializer(GWSerializer):
    owner_name = serializers.SerializerMethodField()
    next_follow_up = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        exclude = ["deleted_at", "deleted_by", "delete_reason"]

    def get_owner_name(self, o):
        return str(o.owner) if o.owner_id else ""

    def get_next_follow_up(self, o):
        f = o.follow_ups.filter(status="open").order_by("due_at").first()
        return f.due_at if f else None

    def validate_phone(self, v):
        p = normalize_phone(v)
        if not p:
            raise serializers.ValidationError("Enter a valid mobile number.")
        return p


class FollowUpSerializer(GWSerializer):
    assigned_name = serializers.SerializerMethodField()
    lead_name = serializers.CharField(source="lead.name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")

    class Meta:
        model = FollowUp
        fields = "__all__"
        read_only_fields = ["done_at", "reminded"]

    def get_assigned_name(self, o):
        return str(o.assigned_to) if o.assigned_to_id else ""


class TagViewSet(GWModelViewSet):
    module = "crm"
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    scope_fields = ()
    pagination_class = None
    ordering = ["name"]

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return Response(status=204)


class LeadViewSet(GWModelViewSet):
    module = "crm"
    queryset = Lead.objects.select_related("owner", "customer").prefetch_related("tags", "follow_ups")
    serializer_class = LeadSerializer
    search_fields = ["name", "phone", "email", "interest"]
    filterset_fields = ["stage", "source", "owner"]
    scope_fields = ("owner", "created_by")
    action_permissions = {"activity": "edit", "convert": "edit", "pipeline": "view"}

    def perform_create(self, serializer):
        obj = super().perform_create(serializer)
        if not obj.owner_id:
            obj.owner = self.request.user
            obj.save(update_fields=["owner"])
        return obj

    def perform_update(self, serializer):
        old = serializer.instance.stage
        obj = super().perform_update(serializer)
        if old != obj.stage:
            LeadActivity.objects.create(lead=obj, kind="stage", text=f"Stage: {old} → {obj.stage}", by=self.request.user)
        return obj

    @action(detail=False, methods=["get"])
    def pipeline(self, request):
        qs = self.get_queryset()
        out = []
        for code, label in Lead.STAGES:
            items = qs.filter(stage=code)[:50]
            out.append({"stage": code, "label": label, "count": qs.filter(stage=code).count(),
                        "items": LeadSerializer(items, many=True).data})
        return Response(out)

    @action(detail=True, methods=["get", "post"])
    def activity(self, request, pk=None):
        lead = self.get_object()
        if request.method == "POST":
            LeadActivity.objects.create(lead=lead, kind=request.data.get("kind", "note"),
                                        text=(request.data.get("text") or "")[:3000], by=request.user)
        return Response([{"kind": a.kind, "text": a.text, "by": str(a.by) if a.by_id else "", "at": a.at}
                         for a in lead.activities.all()[:100]])

    @action(detail=True, methods=["post"])
    def convert(self, request, pk=None):
        """Create (or link) a customer from the lead."""
        from customers.models import Customer

        lead = self.get_object()
        c = Customer.all_objects.filter(phone=lead.phone).first()
        if not c:
            c = Customer.objects.create(phone=lead.phone, email=lead.email, name=lead.name, source=lead.source,
                                        created_by=request.user)
        lead.customer = c
        lead.stage = "won" if request.data.get("won") else lead.stage
        lead.save()
        audit_log(request, "convert", lead, module="crm")
        return Response(LeadSerializer(lead).data)


class FollowUpViewSet(GWModelViewSet):
    module = "crm"
    queryset = FollowUp.objects.select_related("assigned_to", "lead", "customer")
    serializer_class = FollowUpSerializer
    search_fields = ["title", "note", "lead__name", "customer__name"]
    filterset_fields = ["status", "assigned_to", "lead", "customer"]
    date_filter_field = "due_at"
    scope_fields = ("assigned_to", "created_by")
    ordering = ["due_at"]
    action_permissions = {"done": "edit"}

    def perform_create(self, serializer):
        obj = super().perform_create(serializer)
        if not obj.assigned_to_id:
            obj.assigned_to = self.request.user
            obj.save(update_fields=["assigned_to"])
        return obj

    def destroy(self, request, *args, **kwargs):
        f = self.get_object()
        f.status = "cancelled"
        f.save(update_fields=["status"])
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def done(self, request, pk=None):
        f = self.get_object()
        f.status, f.done_at = "done", timezone.now()
        f.note = (f.note + "\n" + (request.data.get("note") or "")).strip()
        f.save()
        return Response(FollowUpSerializer(f).data)


@api_view(["GET"])
@permission_classes([IsStaffUser])
def segments(request):
    code = request.query_params.get("code")
    if not code:
        return Response(SEGMENTS)
    params = {k: v for k, v in request.query_params.items() if k != "code"}
    qs = segment_queryset(code, params)
    return Response({"count": qs.count(), "sample": list(qs.values("id", "name", "phone")[:20])})
