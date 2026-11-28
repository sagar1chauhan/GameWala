from decimal import Decimal

from django.core import signing
from django.db import transaction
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

from .models import ExchangeRequest


class ExchangeSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    target_name = serializers.CharField(source="target_product.name", read_only=True, default="")
    target_price = serializers.DecimalField(source="target_product.price", read_only=True, max_digits=12, decimal_places=2, default=None)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    invoice_id = serializers.SerializerMethodField()

    class Meta:
        model = ExchangeRequest
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["ex_no", "status", "evaluated_by", "customer_response_at", "source", "preowned_product"]

    def get_invoice_id(self, o):
        inv = o.invoices.exclude(status="cancelled").first()
        return inv.id if inv else None


class ExchangeViewSet(WorkflowMixin, GWModelViewSet):
    module = "exchanges"
    queryset = ExchangeRequest.objects.select_related("customer", "target_product")
    serializer_class = ExchangeSerializer
    search_fields = ["ex_no", "old_device", "old_serial", "customer__name", "customer__phone"]
    filterset_fields = ["status", "customer", "source"]
    date_filter_field = "created_at"
    scope_fields = ("created_by", "evaluated_by")
    notify_event = "exchange_status"
    action_permissions = {"send_offer": "approve", "make_invoice": "add"}

    def perform_create(self, serializer):
        obj = serializer.save(ex_no=next_code("EX", 6), created_by=self.request.user, source="staff")
        add_history(obj, obj.status, self.request.user, public_message=obj.public_message_for(obj.status))
        audit_log(self.request, "create", obj, module="exchanges")
        return obj

    def on_status_change(self, obj, old, new, data):
        if new == "old_device_received" and data.get("add_to_inventory") and not obj.preowned_product_id:
            obj.preowned_product = add_preowned_product(obj.old_device, obj.offered_value, obj.old_serial,
                                                        f"Exchange {obj.ex_no}", self.request.user)

    @action(detail=True, methods=["post"], url_path="send-offer")
    def send_offer(self, request, pk=None):
        ex = self.get_object()
        try:
            ex.offered_value = Decimal(str(request.data.get("offered_value")))
        except Exception:
            return Response({"detail": "Enter the exchange value."}, status=400)
        ex.evaluation_notes = request.data.get("evaluation_notes", ex.evaluation_notes)
        ex.offer_valid_till = request.data.get("offer_valid_till") or None
        ex.evaluated_by = request.user
        ex.status = "offer_sent"
        ex.save()
        add_history(ex, "offer_sent", request.user, public_message=ex.public_message_for("offer_sent"))
        from notifications.service import notify_customer_status

        notify_customer_status("exchange_status", ex, "offer_sent")
        audit_log(request, "offer", ex, module="exchanges", after={"offered_value": str(ex.offered_value)})
        return Response(ExchangeSerializer(ex).data)

    @action(detail=True, methods=["post"], url_path="make-invoice")
    def make_invoice(self, request, pk=None):
        """Draft bill for the new product with the exchange value adjusted."""
        from billing.services import save_draft

        ex = self.get_object()
        if ex.status not in ("accepted", "old_device_received"):
            return Response({"detail": "Customer must accept the offer first."}, status=400)
        if not ex.target_product_id:
            return Response({"detail": "Choose the new product first."}, status=400)
        existing = ex.invoices.exclude(status="cancelled").first()
        if existing:
            return Response({"id": existing.id})
        inv = save_draft({"kind": request.data.get("kind", "gst"), "customer": ex.customer_id, "exchange": ex.id,
                          "exchange_adjustment": ex.offered_value or 0,
                          "items": [{"product": ex.target_product_id, "qty": 1}]}, request.user)
        audit_log(request, "invoice_from_exchange", ex, module="exchanges")
        return Response({"id": inv.id})


def add_preowned_product(name, cost, serial, ref, user):
    from catalog.models import Category, Product
    from catalog.stock import adjust_stock

    cat = Category.objects.filter(slug__icontains="pre-owned").first()
    p = Product.objects.create(name=f"{name} (Pre-owned)", sku=next_code("PO", 5), condition="preowned",
                               price=(cost or 0) * Decimal("1.25"), cost_price=cost or 0, category=cat, is_active=False,
                               track_serial=bool(serial), short_description=f"Bought back – {ref}")
    adjust_stock(p.id, 1, "buyback", ref, user=user)
    if serial:
        from catalog.models import SerialNumber

        SerialNumber.objects.get_or_create(serial=serial, defaults={"product": p, "reference": ref})
    return p


# ---------------------------------------------------------------- public offer accept / reject (exchange + sell)
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def offer(request, kind, token):
    from buyback.models import SellRequest

    try:
        data = signing.loads(token, salt="offer", max_age=60 * 60 * 24 * 10)
    except signing.BadSignature:
        return Response({"detail": "This link is not valid or has expired."}, status=404)
    if data.get("k") != kind:
        return Response({"detail": "Invalid link."}, status=404)
    obj = (ExchangeRequest if kind == "exchange" else SellRequest).objects.filter(pk=data.get("id")).first()
    if not obj:
        return Response({"detail": "Not found."}, status=404)
    value = obj.offered_value if kind == "exchange" else obj.offer_price
    if request.method == "POST":
        if obj.status != "offer_sent":
            return Response({"detail": "This offer was already answered."}, status=400)
        ok = request.data.get("decision") == "accept"
        with transaction.atomic():
            obj.status = "accepted" if ok else "rejected"
            obj.customer_response_at = timezone.now()
            if kind == "sell" and ok and request.data.get("payout_method"):
                obj.payout_method = request.data["payout_method"][:10]
                obj.payout_details = (request.data.get("payout_details") or "")[:200]
            obj.save()
            add_history(obj, obj.status, None, note=f"Customer {'accepted' if ok else 'rejected'} the offer",
                        public_message=obj.public_message_for(obj.status) if ok else "You declined the offer.")
    return Response({"ref": obj.ex_no if kind == "exchange" else obj.sr_no,
                     "item": obj.old_device if kind == "exchange" else obj.item_name,
                     "target": (obj.target_product.name if obj.target_product_id else obj.target_description) if kind == "exchange" else "",
                     "target_price": str(obj.target_product.price) if kind == "exchange" and obj.target_product_id else "",
                     "value": str(value or ""), "status": obj.status, "notes": obj.evaluation_notes if kind == "exchange" else obj.review_notes,
                     "customer": obj.customer.name})


__all__ = ["has_perm"]
