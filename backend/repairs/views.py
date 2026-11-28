from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from audit.service import audit_log
from core.numbering import next_code
from core.permissions import has_perm
from core.throttles import PublicThrottle
from core.viewsets import GWModelViewSet, add_history
from core.workflow import WorkflowMixin

from .models import RepairJob


def check_warranty(customer, serial="", product_name="", product_id=None):
    """Look up past bills: serial first, then same customer + product."""
    from billing.models import WarrantyRecord

    today = timezone.localdate()
    qs = WarrantyRecord.objects.filter(void=False).select_related("invoice_item__invoice")
    rec = qs.filter(serial__iexact=serial).first() if serial else None
    if not rec and customer is not None:
        cond = Q(customer=customer)
        if product_id:
            cond &= Q(product_id=product_id)
        elif product_name:
            cond &= Q(product_name__icontains=product_name[:40])
        else:
            cond = Q(pk=-1)
        rec = qs.filter(cond).order_by("-end_date").first()
    if not rec:
        return {"status": "unknown", "until": None, "invoice": None, "purchase_date": None}
    inv = rec.invoice_item.invoice if rec.invoice_item_id else None
    return {"status": "in_warranty" if rec.end_date >= today else "expired", "until": rec.end_date,
            "invoice": inv.id if inv else None, "invoice_number": inv.number if inv else "",
            "purchase_date": rec.start_date, "product_name": rec.product_name}


class RepairSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    received_by_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True, default="")

    class Meta:
        model = RepairJob
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["job_no", "received_by", "status", "warranty_status", "warranty_until", "estimate_status",
                            "completed_at", "delivered_at"]

    def get_received_by_name(self, o):
        return str(o.received_by) if o.received_by_id else ""

    def get_assigned_to_name(self, o):
        return str(o.assigned_to) if o.assigned_to_id else ""


class RepairViewSet(WorkflowMixin, GWModelViewSet):
    module = "repairs"
    queryset = RepairJob.objects.select_related("customer", "received_by", "assigned_to", "invoice")
    serializer_class = RepairSerializer
    search_fields = ["job_no", "product_name", "serial", "customer__name", "customer__phone", "model"]
    filterset_fields = ["status", "assigned_to", "received_by", "warranty_status", "priority", "customer"]
    date_filter_field = "created_at"
    scope_fields = ("assigned_to", "received_by", "created_by")
    notify_event = "repair_status"
    action_permissions = {"assign": "approve", "send_estimate": "edit", "warranty_lookup": "view", "my_jobs": "view",
                          "make_invoice": "add", "ship": "edit"}

    def perform_create(self, serializer):
        d = serializer.validated_data
        w = check_warranty(d["customer"], d.get("serial", ""), d.get("product_name", ""),
                           d.get("product").id if d.get("product") else None)
        obj = serializer.save(job_no=next_code("RJ", 6), received_by=self.request.user, created_by=self.request.user,
                              warranty_status=w["status"], warranty_until=w["until"], invoice_id=w["invoice"],
                              purchase_date=d.get("purchase_date") or w["purchase_date"], status="received")
        add_history(obj, "received", self.request.user, note=f"Received by {self.request.user}",
                    public_message=obj.public_message_for("received"))
        audit_log(self.request, "create", obj, module="repairs")
        from notifications.service import notify_customer_status

        notify_customer_status("repair_status", obj, "received")
        if obj.intake_mode == "pickup" and self.request.data.get("create_pickup"):
            from shipping.services import draft_shipment

            draft_shipment(obj, direction="reverse", user=self.request.user)
        return obj

    def update(self, request, *args, **kwargs):
        obj = self.get_object()
        data = request.data
        if not has_perm(request.user, "repairs", "approve"):
            # technicians / staff can only update the work fields
            allowed = {"inspection_notes", "parts_needed", "estimated_charges", "estimated_days", "internal_notes",
                       "final_charges", "condition_notes"}
            data = {k: v for k, v in request.data.items() if k in allowed}
        ser = self.get_serializer(obj, data=data, partial=True)
        ser.is_valid(raise_exception=True)
        self.perform_update(ser)
        obj.refresh_from_db()
        if obj.estimated_days and not obj.expected_completion_date:
            obj.expected_completion_date = timezone.localdate() + timedelta(days=obj.estimated_days)
            obj.save(update_fields=["expected_completion_date"])
        return Response(self.get_serializer(obj).data)

    partial_update = update

    def on_status_change(self, obj, old, new, data):
        if new == "repair_completed" and not obj.completed_at:
            obj.completed_at = timezone.now()
        if new == "delivered":
            obj.delivered_at = timezone.now()
        if new == "estimate_approved":
            obj.estimate_status = "approved"
        if new in ("in_repair", "waiting_parts") and obj.estimated_days and not obj.expected_completion_date:
            obj.expected_completion_date = timezone.localdate() + timedelta(days=obj.estimated_days)

    @action(detail=False, methods=["get"], url_path="warranty-lookup")
    def warranty_lookup(self, request):
        from customers.models import Customer

        c = Customer.objects.filter(pk=request.query_params.get("customer")).first()
        w = check_warranty(c, request.query_params.get("serial", ""), request.query_params.get("product_name", ""),
                           request.query_params.get("product"))
        return Response(w)

    @action(detail=False, methods=["get"], url_path="my-jobs")
    def my_jobs(self, request):
        qs = RepairJob.objects.filter(assigned_to=request.user).exclude(status__in=["delivered", "cancelled", "rejected"]) \
            .select_related("customer", "received_by").order_by("expected_completion_date", "-id")
        return Response(RepairSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        from accounts.models import User

        job = self.get_object()
        tech = User.objects.filter(pk=request.data.get("assigned_to"), is_customer=False, is_active=True).first()
        if not tech:
            return Response({"detail": "Choose a technician."}, status=400)
        job.assigned_to = tech
        if job.status in ("received", "requested"):
            job.status = "inspection_pending"
        if request.data.get("estimated_days"):
            job.estimated_days = int(request.data["estimated_days"])
            job.expected_completion_date = timezone.localdate() + timedelta(days=job.estimated_days)
        job.save()
        add_history(job, job.status, request.user, note=f"Assigned to {tech}", public_message=job.public_message_for(job.status))
        from notifications.service import notify_user

        notify_user(tech, f"New repair job {job.job_no}", f"{job.product_name} – {job.problem}. Received by {job.received_by}.",
                    link=f"/admin/repairs/{job.pk}")
        audit_log(request, "assign", job, module="repairs", extra=str(tech))
        return Response(RepairSerializer(job).data)

    @action(detail=True, methods=["post"], url_path="send-estimate")
    def send_estimate(self, request, pk=None):
        job = self.get_object()
        try:
            job.estimated_charges = request.data.get("estimated_charges", job.estimated_charges)
            job.estimated_days = int(request.data.get("estimated_days") or job.estimated_days or 0) or None
        except (TypeError, ValueError):
            return Response({"detail": "Days must be a number."}, status=400)
        if job.estimated_charges in (None, ""):
            return Response({"detail": "Enter estimated charges."}, status=400)
        if job.estimated_days:
            job.expected_completion_date = timezone.localdate() + timedelta(days=job.estimated_days)
        job.inspection_notes = request.data.get("inspection_notes", job.inspection_notes)
        job.parts_needed = request.data.get("parts_needed", job.parts_needed)
        job.status, job.estimate_status = "estimate_sent", "sent"
        job.save()
        token = signing.dumps({"r": job.pk}, salt="repair-estimate")
        link = f"{settings.FRONTEND_URL}/estimate/{token}"
        add_history(job, "estimate_sent", request.user, public_message=job.public_message_for("estimate_sent"))
        from notifications.service import notify

        notify("repair_estimate", customer=job.customer,
               context={"job_no": job.job_no, "product": job.product_name, "amount": job.estimated_charges,
                        "days": job.estimated_days or "-", "expected_date": job.expected_completion_date or "-", "link": link})
        audit_log(request, "estimate", job, module="repairs", after={"charges": str(job.estimated_charges)})
        data = RepairSerializer(job).data
        if settings.DEBUG:
            data["dev_link"] = link
        return Response(data)

    @action(detail=True, methods=["post"], url_path="make-invoice")
    def make_invoice(self, request, pk=None):
        from billing.services import save_draft

        job = self.get_object()
        amount = job.final_charges or job.estimated_charges
        if amount in (None, ""):
            return Response({"detail": "Set final charges first."}, status=400)
        inv = save_draft({"kind": request.data.get("kind", "gst"), "customer": job.customer_id, "repair": job.id,
                          "items": [{"description": f"Repair service – {job.product_name} ({job.job_no})", "qty": 1,
                                     "unit_price": amount, "gst_rate": request.data.get("gst_rate", 18),
                                     "hsn_code": request.data.get("hsn", "998713")}]}, request.user)
        return Response({"id": inv.id})


# ---------------------------------------------------------------- public estimate approval
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def estimate(request, token):
    try:
        data = signing.loads(token, salt="repair-estimate", max_age=60 * 60 * 24 * 14)
    except signing.BadSignature:
        return Response({"detail": "This link is not valid or has expired."}, status=404)
    job = RepairJob.objects.filter(pk=data.get("r")).select_related("customer").first()
    if not job:
        return Response({"detail": "Not found."}, status=404)
    if request.method == "POST":
        if job.estimate_status != "sent":
            return Response({"detail": "This estimate was already answered."}, status=400)
        ok = request.data.get("decision") == "approve"
        with transaction.atomic():
            job.estimate_status = "approved" if ok else "rejected"
            job.status = "estimate_approved" if ok else "ready_for_pickup"
            job.save()
            add_history(job, job.status, None, note=f"Customer {'approved' if ok else 'rejected'} estimate",
                        public_message="You approved the estimate. Repair will start soon." if ok else
                        "You declined the estimate. Please collect your device from the shop.")
        from notifications.service import notify_user

        for u in filter(None, [job.assigned_to, job.received_by]):
            notify_user(u, f"Estimate {'approved' if ok else 'rejected'} – {job.job_no}", link=f"/admin/repairs/{job.pk}")
    return Response({"job_no": job.job_no, "product": job.product_name, "problem": job.problem,
                     "inspection_notes": job.inspection_notes, "estimated_charges": str(job.estimated_charges or ""),
                     "estimated_days": job.estimated_days, "expected_completion_date": job.expected_completion_date,
                     "estimate_status": job.estimate_status, "customer": job.customer.name})
