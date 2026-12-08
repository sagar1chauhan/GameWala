import hmac

from django.apps import apps
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.service import audit_log
from core.india import is_valid_pin
from core.permissions import has_perm
from core.throttles import PublicThrottle
from core.viewsets import GWModelViewSet
from site_settings.integrations import get_config, get_mode
from site_settings.service import get_setting

from .models import Shipment
from .provider import STATUS_MAP, Shiprocket, ShiprocketError, provider
from .services import book, draft_shipment, refresh, set_status


class EventSerializer(serializers.Serializer):
    status = serializers.CharField()
    description = serializers.CharField()
    location = serializers.CharField()
    at = serializers.DateTimeField()


class ShipmentSerializer(serializers.ModelSerializer):
    events = EventSerializer(many=True, read_only=True)
    target_type = serializers.SerializerMethodField()
    admin_confirmed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = "__all__"
        read_only_fields = ["status", "admin_confirmed_by", "admin_confirmed_at", "client_confirmed_at", "mode",
                            "sr_order_id", "sr_shipment_id", "awb", "label_url", "manifest_url", "tracking_url",
                            "content_type", "object_id", "ref", "last_error"]

    def get_target_type(self, o):
        return o.content_type.model

    def get_admin_confirmed_by_name(self, o):
        return str(o.admin_confirmed_by) if o.admin_confirmed_by_id else ""


TARGETS = {"order": "cart_orders.Order", "repair": "repairs.RepairJob", "return": "returns_mgmt.ReturnRequest",
           "exchange": "upgrades.ExchangeRequest", "sell": "buyback.SellRequest"}


class ShipmentViewSet(GWModelViewSet):
    module = "shipping"
    queryset = Shipment.objects.select_related("content_type", "admin_confirmed_by").prefetch_related("events")
    serializer_class = ShipmentSerializer
    search_fields = ["ref", "awb", "name", "phone", "pincode"]
    filterset_fields = ["status", "direction", "mode", "client_confirmed"]
    date_filter_field = "created_at"
    scope_fields = ()
    action_permissions = {"confirm": "approve", "book": "approve", "refresh_status": "view", "cancel": "approve",
                          "rates": "view", "simulate": "edit"}

    def create(self, request, *args, **kwargs):
        """Body: {target: 'order'|'repair'|…, id, direction}"""
        label = TARGETS.get(request.data.get("target"))
        if not label:
            return Response({"detail": "Choose what to ship."}, status=400)
        model = apps.get_model(label)
        obj = model.objects.filter(pk=request.data.get("id")).first()
        if not obj:
            return Response({"detail": "Record not found."}, status=404)
        sh = draft_shipment(obj, request.data.get("direction", "forward"), request.user)
        audit_log(request, "create", sh, module="shipping")
        return Response(ShipmentSerializer(sh).data, status=201)

    def destroy(self, request, *args, **kwargs):
        return self.cancel(request, kwargs.get("pk"))

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        sh = self.get_object()
        if request.data.get("admin", True):
            sh.admin_confirmed_by, sh.admin_confirmed_at = request.user, timezone.now()
        if request.data.get("client_confirmed"):
            sh.client_confirmed, sh.client_confirmed_at = True, timezone.now()
        for f in ("weight_kg", "length_cm", "breadth_cm", "height_cm", "courier_id", "courier"):
            if request.data.get(f) not in (None, ""):
                setattr(sh, f, request.data[f])
        if sh.status == "draft":
            sh.status = "awaiting_confirmation"
        sh.save()
        audit_log(request, "confirm", sh, module="shipping", after={"client_confirmed": sh.client_confirmed})
        return Response(ShipmentSerializer(sh).data)

    @action(detail=True, methods=["post"])
    def book(self, request, pk=None):
        sh = self.get_object()
        book(sh, request.user)
        audit_log(request, "book", sh, module="shipping", extra=sh.awb)
        return Response(ShipmentSerializer(sh).data)

    @action(detail=True, methods=["post"], url_path="refresh")
    def refresh_status(self, request, pk=None):
        sh = refresh(self.get_object())
        return Response(ShipmentSerializer(sh).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        sh = self.get_object()
        if sh.status in ("delivered",):
            return Response({"detail": "Delivered shipments cannot be cancelled."}, status=400)
        if sh.status == "cancelled":
            return Response({"detail": "This shipment is already cancelled."}, status=400)
        reason = request.data.get("reason") or "Cancelled by admin"
        # Booked through the live API → cancel it in Shiprocket first (uses the mode it was booked in, not today's mode).
        if sh.mode == "LIVE" and (sh.sr_order_id or sh.awb) and not request.data.get("local_only"):
            try:
                Shiprocket().cancel(sh)
            except ShiprocketError as e:
                return Response({"detail": f"Shiprocket could not cancel it: {str(e)[:300]}. If it is already cancelled in the "
                                           "Shiprocket panel, cancel again and choose 'cancel here only'.", "shiprocket_error": True}, status=502)
            reason += " (also cancelled in Shiprocket)"
        elif request.data.get("local_only"):
            reason += " (cancelled here only – not in Shiprocket)"
        set_status(sh, "cancelled", reason)
        audit_log(request, "cancel", sh, module="shipping")
        return Response(ShipmentSerializer(sh).data)

    @action(detail=False, methods=["get"])
    def rates(self, request):
        prov, mode = provider()
        try:
            data = prov.serviceability(get_setting("store").get("pickup_pincode"), request.query_params.get("pincode"),
                                       request.query_params.get("weight", 1), request.query_params.get("cod") == "1")
        except ShiprocketError as e:
            return Response({"detail": str(e)}, status=502)
        return Response({"mode": mode, "couriers": data})


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def pin_check(request):
    """Storefront 'delivery to PIN' check."""
    pin = request.query_params.get("pincode", "")
    if not is_valid_pin(pin):
        return Response({"serviceable": False, "message": "Enter a valid 6 digit PIN code."})
    prov, _ = provider()
    try:
        couriers = prov.serviceability(get_setting("store").get("pickup_pincode"), pin, request.query_params.get("weight", 1),
                                       request.query_params.get("cod") == "1")
    except ShiprocketError:
        return Response({"serviceable": None, "message": "Could not check right now. We deliver across India."})
    if not couriers:
        return Response({"serviceable": False, "message": "Delivery not available to this PIN. Please contact us on WhatsApp."})
    fastest = min(couriers, key=lambda c: int(str(c.get("days") or 99).split("-")[0] or 99))
    return Response({"serviceable": True, "days": fastest.get("days"), "etd": fastest.get("etd"),
                     "message": f"Delivery in about {fastest.get('days')} days", "cod": request.query_params.get("cod") == "1"})


class ShiprocketWebhook(APIView):
    """Configure in Shiprocket → Settings → API → Webhooks with header x-api-key = SHIPROCKET_WEBHOOK_TOKEN."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        expected = get_config("shiprocket").get("webhook_token") or ""
        got = request.headers.get("x-api-key") or ""
        if get_mode("shiprocket") == "LIVE" and not (expected and hmac.compare_digest(expected, got)):
            return Response({"detail": "unauthorised"}, status=401)
        d = request.data or {}
        awb = str(d.get("awb") or "")
        sh = Shipment.objects.filter(awb=awb).first() if awb else None
        if not sh:
            return Response({"ok": True})
        status = STATUS_MAP.get(str(d.get("current_status") or d.get("shipment_status") or "").upper())
        if status and status != sh.status:
            set_status(sh, status, str(d.get("current_status", "")), str(d.get("scans", [{}])[-1].get("location", "") if d.get("scans") else ""),
                       raw=d)
        return Response({"ok": True})


@api_view(["POST"])
@permission_classes([AllowAny])
def simulate_tick(request):
    """MOCK only: advance every open simulated shipment one step (also run by `manage.py simulate_shipments`)."""
    if get_mode("shiprocket") == "LIVE" or not (request.user.is_authenticated and has_perm(request.user, "shipping", "edit")):
        return Response({"detail": "Not available."}, status=403)
    n = 0
    for sh in Shipment.objects.filter(mode="MOCK").exclude(status__in=["delivered", "cancelled", "rto", "awaiting_confirmation", "draft", "failed"]):
        refresh(sh)
        n += 1
    return Response({"advanced": n})