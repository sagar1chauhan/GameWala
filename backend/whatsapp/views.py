import json

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.service import audit_log
from core.viewsets import GWModelViewSet
from site_settings.integrations import get_config

from . import service
from .models import Campaign, CampaignRecipient, Conversation, QuickReply, WAMessage, WATemplate


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = WATemplate
        fields = "__all__"
        read_only_fields = ["status", "meta_id", "rejection_reason"]

    def validate_name(self, v):
        import re

        if not re.match(r"^[a-z0-9_]+$", v):
            raise serializers.ValidationError("Use only lowercase letters, numbers and underscore.")
        return v


class WATemplateViewSet(GWModelViewSet):
    module = "whatsapp"
    queryset = WATemplate.objects.all()
    serializer_class = TemplateSerializer
    search_fields = ["name", "body"]
    filterset_fields = ["status", "category", "language"]
    scope_fields = ()
    action_permissions = {"submit": "manage", "sync": "manage"}

    def destroy(self, request, *args, **kwargs):
        t = self.get_object()
        if Campaign.all_objects.filter(template=t).exists():
            return Response({"detail": "Template is used by a campaign."}, status=409)
        t.delete()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        t = service.submit_template(self.get_object())
        audit_log(request, "wa_template_submit", t, module="whatsapp")
        return Response(TemplateSerializer(t).data)

    @action(detail=False, methods=["post"])
    def sync(self, request):
        n = service.sync_templates()
        return Response({"updated": n})


class CampaignSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source="template.name", read_only=True)

    class Meta:
        model = Campaign
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["status", "total", "sent", "delivered", "read", "failed", "skipped", "started_at", "finished_at"]


class CampaignViewSet(GWModelViewSet):
    module = "whatsapp"
    queryset = Campaign.objects.select_related("template")
    serializer_class = CampaignSerializer
    search_fields = ["name"]
    filterset_fields = ["status"]
    scope_fields = ()
    action_permissions = {"launch": "approve", "cancel": "approve", "recipients": "view", "retry_failed": "edit",
                          "run_now": "approve"}

    @action(detail=True, methods=["post"])
    def launch(self, request, pk=None):
        c = self.get_object()
        if c.status not in ("draft",):
            return Response({"detail": "Campaign already launched."}, status=400)
        if c.template.status != "approved":
            return Response({"detail": "Template must be approved by Meta first (use Sync)."}, status=400)
        service.build_recipients(c)
        c.status = "scheduled"
        c.save(update_fields=["status"])
        audit_log(request, "campaign_launch", c, module="whatsapp", extra=f"{c.total} recipients")
        if not c.scheduled_at or c.scheduled_at <= timezone.now():
            service.run_campaign_batch(c)
        return Response(CampaignSerializer(c).data)

    @action(detail=True, methods=["post"], url_path="run-now")
    def run_now(self, request, pk=None):
        c = self.get_object()
        n = service.run_campaign_batch(c)
        return Response({"sent": n, "campaign": CampaignSerializer(c).data})

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        c = self.get_object()
        c.status = "cancelled"
        c.save(update_fields=["status"])
        return Response(CampaignSerializer(c).data)

    @action(detail=True, methods=["post"], url_path="retry-failed")
    def retry_failed(self, request, pk=None):
        c = self.get_object()
        n = c.recipients.filter(status="failed").update(status="queued", attempts=0, error="")
        if n and c.status == "completed":
            c.status = "running"
            c.save(update_fields=["status"])
        return Response({"requeued": n})

    @action(detail=True, methods=["get"])
    def recipients(self, request, pk=None):
        c = self.get_object()
        qs = c.recipients.select_related("customer").order_by("id")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        page = self.paginate_queryset(qs)
        data = [{"id": r.id, "phone": r.phone, "name": r.customer.name if r.customer_id else "", "status": r.status,
                 "error": r.error, "sent_at": r.sent_at} for r in page]
        return self.get_paginated_response(data)


class ConversationSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    assigned_name = serializers.SerializerMethodField()
    in_session = serializers.SerializerMethodField()
    opted_in = serializers.BooleanField(source="customer.whatsapp_opt_in", read_only=True, default=False)

    class Meta:
        model = Conversation
        fields = "__all__"

    def get_assigned_name(self, o):
        return str(o.assigned_to) if o.assigned_to_id else ""

    def get_in_session(self, o):
        return service.within_session(o)


class ConversationViewSet(GWModelViewSet):
    module = "whatsapp"
    queryset = Conversation.objects.select_related("customer", "assigned_to")
    serializer_class = ConversationSerializer
    search_fields = ["phone", "name", "customer__name", "last_message"]
    filterset_fields = ["status", "assigned_to"]
    scope_fields = ()
    ordering = ["-last_message_at"]
    action_permissions = {"messages": "view", "send": "add", "assign": "edit", "note": "edit", "simulate_inbound": "edit",
                          "start": "add"}

    def destroy(self, request, *args, **kwargs):
        c = self.get_object()
        c.status = "closed"
        c.save(update_fields=["status"])
        return Response(status=204)

    @action(detail=True, methods=["get"])
    def messages(self, request, pk=None):
        c = self.get_object()
        if c.unread:
            c.unread = 0
            c.save(update_fields=["unread"])
        msgs = c.messages.select_related("sent_by").order_by("-id")[:200]
        return Response([{"id": m.id, "direction": m.direction, "type": m.type, "body": m.body, "status": m.status,
                          "error": m.error, "note": m.is_internal_note, "by": str(m.sent_by) if m.sent_by_id else "",
                          "at": m.created_at, "media": m.media_url} for m in reversed(msgs)])

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        c = self.get_object()
        text = (request.data.get("text") or "").strip()
        tpl_id = request.data.get("template")
        if tpl_id:
            t = WATemplate.objects.filter(pk=tpl_id, status="approved").first()
            if not t:
                return Response({"detail": "Choose an approved template."}, status=400)
            params = request.data.get("params") or []
            ok, mid, err = service.send_template(c.phone, t.name, t.language, params)
            m = service.record_out(c, f"[template {t.name}] {t.body}", "template", mid, "sent" if ok else "failed", err, request.user)
        else:
            if not text:
                return Response({"detail": "Type a message."}, status=400)
            if not service.within_session(c) and not service.is_mock():
                return Response({"detail": "24-hour window closed. Send an approved template instead.", "needs_template": True}, status=400)
            ok, mid, err = service.send_text(c.phone, text)
            m = service.record_out(c, text, "text", mid, "sent" if ok else "failed", err, request.user)
        if not ok:
            return Response({"detail": f"Not sent: {err}"}, status=502)
        return Response({"id": m.id, "status": m.status})

    @action(detail=True, methods=["post"])
    def note(self, request, pk=None):
        c = self.get_object()
        WAMessage.objects.create(conversation=c, direction="out", type="note", body=(request.data.get("text") or "")[:2000],
                                 is_internal_note=True, status="note", sent_by=request.user)
        return Response({"ok": True})

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        c = self.get_object()
        c.assigned_to_id = request.data.get("assigned_to") or None
        c.status = request.data.get("status", c.status)
        c.save()
        return Response(ConversationSerializer(c).data)

    @action(detail=False, methods=["post"])
    def start(self, request):
        from core.india import normalize_phone

        phone = normalize_phone(request.data.get("phone", ""))
        if not phone:
            return Response({"detail": "Enter a valid mobile number."}, status=400)
        c = service.get_conversation(phone)
        return Response(ConversationSerializer(c).data)

    @action(detail=True, methods=["post"], url_path="simulate-inbound")
    def simulate_inbound(self, request, pk=None):
        """MOCK only – pretend the customer replied (opens the 24 h window)."""
        if not service.is_mock():
            return Response({"detail": "Only in MOCK mode."}, status=400)
        c = self.get_object()
        service.handle_webhook({"entry": [{"changes": [{"value": {"messages": [
            {"from": f"91{c.phone}", "id": f"wamid.SIM{timezone.now().timestamp()}", "type": "text",
             "text": {"body": request.data.get("text") or "Hi, is PS5 available?"}}]}}]}]})
        return Response({"ok": True})


class QuickReplySerializer(serializers.ModelSerializer):
    class Meta:
        model = QuickReply
        fields = "__all__"


class QuickReplyViewSet(GWModelViewSet):
    module = "whatsapp"
    queryset = QuickReply.objects.all()
    serializer_class = QuickReplySerializer
    scope_fields = ()
    pagination_class = None

    def destroy(self, request, *args, **kwargs):
        self.get_object().delete()
        return Response(status=204)


class WhatsAppWebhook(APIView):
    """GET = Meta verification handshake, POST = messages + status updates (X-Hub-Signature-256 checked)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        p = request.query_params
        if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") and \
                p.get("hub.verify_token") == (get_config("whatsapp").get("verify_token") or ""):
            return HttpResponse(p.get("hub.challenge", ""), content_type="text/plain")
        return HttpResponse("forbidden", status=403)

    def post(self, request):
        body = request.body
        if not service.verify_signature(body, request.headers.get("X-Hub-Signature-256", "")):
            return HttpResponse("bad signature", status=401)
        service.handle_webhook(json.loads(body or b"{}"))
        return HttpResponse("ok")


__all__ = ["CampaignRecipient"]
