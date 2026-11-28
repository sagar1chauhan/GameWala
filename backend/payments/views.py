import json
from decimal import Decimal
from urllib.parse import quote

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.service import audit_log
from cart_orders.models import Order
from cart_orders.services import mark_paid
from cart_orders.views import can_access_order
from core.pdfkit import qr_svg
from core.throttles import PublicThrottle
from core.uploads import DOC_EXT, validate_upload
from core.viewsets import GWModelViewSet, add_history
from site_settings.integrations import get_config, get_mode
from site_settings.service import get_setting

from . import razorpay
from .models import Payment, WebhookEvent


def _order_for(request, number):
    o = Order.objects.filter(number=number).first()
    if not o or not can_access_order(request, o):
        return None
    return o


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def razorpay_start(request, number):
    o = _order_for(request, number)
    if not o or o.payment_method != "razorpay":
        return Response({"detail": "Order not found."}, status=404)
    if o.payment_status == "paid":
        return Response({"detail": "Already paid."}, status=400)
    rz, mode = razorpay.create_order(int(o.total * 100), o.number, {"order": o.number})
    p = Payment.objects.create(order=o, method="razorpay", amount=o.total, mode=mode, razorpay_order_id=rz["id"], raw=rz)
    b = get_setting("business")
    return Response({"mode": mode, "key_id": razorpay.key_id(), "razorpay_order_id": rz["id"], "amount": int(o.total * 100),
                     "currency": "INR", "name": b.get("shop_name"), "description": f"Order {o.number}",
                     "prefill": {"name": o.name, "email": o.email, "contact": o.phone}, "payment_id": p.id})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def razorpay_verify(request, number):
    o = _order_for(request, number)
    if not o:
        return Response({"detail": "Order not found."}, status=404)
    rid = request.data.get("razorpay_order_id")
    pid = request.data.get("razorpay_payment_id")
    sig = request.data.get("razorpay_signature")
    p = Payment.objects.filter(order=o, razorpay_order_id=rid).first()
    if not p:
        return Response({"detail": "Payment not found."}, status=404)
    if not razorpay.verify_payment_signature(rid, pid, sig, razorpay.key_secret()):
        p.status = "failed"
        p.note = "Signature mismatch"
        p.save(update_fields=["status", "note"])
        return Response({"detail": "Payment verification failed. If money was deducted it will be refunded automatically."}, status=400)
    with transaction.atomic():
        p.razorpay_payment_id, p.razorpay_signature = pid, sig
        p.status, p.paid_at = "paid", timezone.now()
        p.save()
        if o.payment_status != "paid":
            mark_paid(o, note=f"Razorpay {pid}")
    return Response({"ok": True, "order": o.number})


@api_view(["POST"])
@permission_classes([AllowAny])
def razorpay_mock_pay(request, number):
    """Local testing only: simulates the Razorpay popup success (MOCK mode)."""
    if get_mode("razorpay") == "LIVE":
        return Response({"detail": "Not available in LIVE mode."}, status=403)
    o = _order_for(request, number)
    p = Payment.objects.filter(order=o, method="razorpay").first() if o else None
    if not p:
        return Response({"detail": "Start payment first."}, status=400)
    import hashlib
    import hmac
    import secrets

    pid = "pay_MOCK" + secrets.token_hex(6)
    sig = hmac.new(razorpay.mock_secret().encode(), f"{p.razorpay_order_id}|{pid}".encode(), hashlib.sha256).hexdigest()
    return Response({"razorpay_order_id": p.razorpay_order_id, "razorpay_payment_id": pid, "razorpay_signature": sig})


class RazorpayWebhook(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    csrf_exempt_api = True

    def post(self, request):
        body = request.body
        secret = get_config("razorpay").get("webhook_secret") if get_mode("razorpay") == "LIVE" else razorpay.mock_secret()
        if not razorpay.verify_webhook_signature(body, request.headers.get("X-Razorpay-Signature"), secret):
            return Response({"detail": "bad signature"}, status=400)
        data = json.loads(body or b"{}")
        event_id = request.headers.get("X-Razorpay-Event-Id") or f"{data.get('event')}:{data.get('created_at')}"
        try:
            with transaction.atomic():
                WebhookEvent.objects.create(source="razorpay", event_id=event_id, event=data.get("event", ""), payload=data)
        except IntegrityError:
            return Response({"ok": True, "duplicate": True})
        ent = (data.get("payload", {}).get("payment", {}) or {}).get("entity", {})
        rid, pid = ent.get("order_id"), ent.get("id")
        p = Payment.objects.filter(razorpay_order_id=rid).select_related("order").first() if rid else None
        if p and data.get("event") in ("payment.captured", "order.paid") and p.status != "paid":
            with transaction.atomic():
                p.status, p.razorpay_payment_id, p.paid_at = "paid", pid or p.razorpay_payment_id, timezone.now()
                p.save()
                if p.order.payment_status != "paid":
                    mark_paid(p.order, note="Razorpay webhook")
        elif p and data.get("event") == "payment.failed" and p.status != "paid":
            p.status = "failed"
            p.note = (ent.get("error_description") or "")[:255]
            p.save(update_fields=["status", "note"])
        return Response({"ok": True})


@api_view(["GET"])
@permission_classes([AllowAny])
def upi_details(request, number):
    o = _order_for(request, number)
    if not o:
        return Response({"detail": "Order not found."}, status=404)
    bank = get_setting("bank")
    upi_id = bank.get("upi_id")
    uri = (f"upi://pay?pa={quote(upi_id or '')}&pn={quote(bank.get('upi_payee_name') or 'GameWala')}"
           f"&am={o.total:.2f}&cu=INR&tn={quote(o.number)}") if upi_id else ""
    return Response({"upi_id": upi_id, "upi_uri": uri, "qr_svg": qr_svg(uri) if uri else "", "amount": str(o.total),
                     "bank": {k: bank.get(k) for k in ("account_name", "account_number", "ifsc", "bank_name", "branch")}})


@api_view(["POST"])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@throttle_classes([PublicThrottle])
def manual_submit(request, number):
    o = _order_for(request, number)
    if not o or o.payment_method not in ("upi", "bank"):
        return Response({"detail": "Order not found."}, status=404)
    utr = (request.data.get("utr") or "").strip()
    if len(utr) < 6:
        return Response({"detail": "Enter the UTR / transaction reference number."}, status=400)
    f = request.FILES.get("proof")
    if f:
        validate_upload(f, DOC_EXT)
    if Payment.objects.filter(utr=utr, status__in=["submitted", "paid"]).exclude(order=o).exists():
        return Response({"detail": "This UTR is already used for another order."}, status=400)
    p = Payment.objects.create(order=o, method=o.payment_method, amount=o.total, status="submitted", utr=utr, proof=f, mode="LIVE")
    o.payment_status = "submitted"
    o.save(update_fields=["payment_status"])
    add_history(o, o.status, None, note=f"Payment proof submitted UTR {utr}",
                public_message="Payment details received. We will verify and confirm shortly.")
    return Response({"ok": True, "payment_id": p.id})


# ---------------------------------------------------------------- admin
class PaymentSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.number", read_only=True)
    customer = serializers.CharField(source="order.name", read_only=True)
    proof_url = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = "__all__"

    def get_proof_url(self, o):
        req = self.context.get("request")
        return req.build_absolute_uri(o.proof.url) if (o.proof and req) else None


class PaymentViewSet(GWModelViewSet):
    module = "payments"
    queryset = Payment.objects.select_related("order")
    serializer_class = PaymentSerializer
    search_fields = ["order__number", "utr", "razorpay_payment_id", "order__phone"]
    filterset_fields = ["status", "method", "mode"]
    date_filter_field = "created_at"
    scope_fields = ()
    http_method_names = ["get", "post"]
    action_permissions = {"verify": "approve", "reject": "reject", "refund": "manage"}

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Not allowed."}, status=405)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        p = self.get_object()
        if p.status != "submitted":
            return Response({"detail": "Only submitted payments can be verified."}, status=400)
        with transaction.atomic():
            p.status, p.verified_by, p.verified_at, p.paid_at = "paid", request.user, timezone.now(), timezone.now()
            p.save()
            mark_paid(p.order, request.user, note=f"Manual payment verified (UTR {p.utr})")
        audit_log(request, "approve", p, module="payments", extra=p.utr)
        return Response(PaymentSerializer(p, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        p = self.get_object()
        p.status, p.note = "rejected", (request.data.get("reason") or "")[:255]
        p.verified_by, p.verified_at = request.user, timezone.now()
        p.save()
        p.order.payment_status = "failed"
        p.order.save(update_fields=["payment_status"])
        add_history(p.order, p.order.status, request.user, note=f"Payment rejected: {p.note}",
                    public_message="We could not verify your payment. Please contact the shop.")
        audit_log(request, "reject", p, module="payments", extra=p.note)
        return Response(PaymentSerializer(p, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def refund(self, request, pk=None):
        p = self.get_object()
        if p.status not in ("paid", "partially_refunded"):
            return Response({"detail": "Only paid payments can be refunded."}, status=400)
        amt = Decimal(str(request.data.get("amount") or p.amount - p.refund_amount))
        if amt <= 0 or amt > p.amount - p.refund_amount:
            return Response({"detail": "Refund amount is not valid."}, status=400)
        ref = request.data.get("reference", "")
        if p.method == "razorpay":
            res = razorpay.refund(p.razorpay_payment_id, int(amt * 100))
            ref = res.get("id", ref)
        p.refund_amount += amt
        p.refund_reference = ref[:60]
        p.status = "refunded" if p.refund_amount >= p.amount else "partially_refunded"
        p.save()
        if p.status == "refunded":
            p.order.payment_status = "refunded"
            p.order.save(update_fields=["payment_status"])
        audit_log(request, "refund", p, module="payments", extra=f"{amt} {ref}")
        return Response(PaymentSerializer(p, context={"request": request}).data)


def upi_qr_svg(request):
    """Small helper endpoint for the POS screen: /api/upi-qr?amount=500&note=GW/26-27/0001"""
    bank = get_setting("bank")
    if not bank.get("upi_id"):
        return HttpResponse("", content_type="image/svg+xml")
    uri = (f"upi://pay?pa={quote(bank['upi_id'])}&pn={quote(bank.get('upi_payee_name') or 'GameWala')}"
           f"&am={request.GET.get('amount', '')}&cu=INR&tn={quote(request.GET.get('note', ''))}")
    return HttpResponse(qr_svg(uri), content_type="image/svg+xml")
