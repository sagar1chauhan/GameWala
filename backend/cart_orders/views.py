from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.otp import is_verified
from audit.service import audit_log
from core.india import is_valid_gstin, is_valid_pin, normalize_phone
from core.throttles import PublicThrottle
from core.viewsets import GWModelViewSet, get_history, history_json
from core.workflow import WorkflowMixin

from .models import Coupon, Order, OrderItem, SavedCart
from .services import build_quote, mark_paid, place_order, quote_json, release_stock


def current_customer(request):
    u = request.user
    if u.is_authenticated and u.is_customer:
        return getattr(u, "customer_profile", None)
    return None


def can_access_order(request, order):
    c = current_customer(request)
    if c and order.customer_id == c.id:
        return True
    return order.id in (request.session.get("my_orders") or [])


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def quote(request):
    q = build_quote(request.data.get("items"), request.data.get("coupon", ""), request.data.get("payment_method", ""),
                    request.data.get("delivery_mode", "ship"), current_customer(request))
    c = current_customer(request)
    if c and request.data.get("save", True):
        SavedCart.objects.update_or_create(customer=c, defaults={"items": request.data.get("items") or [], "reminded_at": None})
    return Response(quote_json(q, request))


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def checkout(request):
    from customers.models import Customer

    d = request.data
    addr = d.get("address") or {}
    phone = normalize_phone(addr.get("phone", ""))
    errors = {}
    for f in ("name", "line1", "city", "state", "pincode"):
        if not (addr.get(f) or "").strip():
            errors[f] = "Required"
    if not phone:
        errors["phone"] = "Enter a valid mobile number."
    if addr.get("pincode") and not is_valid_pin(addr["pincode"]):
        errors["pincode"] = "Enter a valid PIN code."
    gstin = (d.get("gstin") or "").strip().upper()
    if gstin and not is_valid_gstin(gstin):
        errors["gstin"] = "GSTIN is not valid."
    if errors:
        return Response({"detail": "Please check the address.", "errors": errors}, status=400)
    customer = current_customer(request)
    if not customer:
        # guest checkout needs OTP verification of the phone number
        if not is_verified(request, "checkout", phone):
            return Response({"detail": "Please verify your mobile number with OTP.", "needs_otp": True}, status=400)
        customer = Customer.all_objects.filter(phone=phone).first()
        if customer and customer.is_deleted:
            return Response({"detail": "Please contact the shop to place an order."}, status=400)
        if not customer:
            customer = Customer.objects.create(phone=phone, email=addr.get("email", ""), name=addr["name"], source="website",
                                               address_line1=addr["line1"], area=addr.get("area", ""), city=addr["city"],
                                               state=addr["state"], pincode=addr["pincode"])
    address = {**addr, "phone": phone, "email": addr.get("email") or customer.email}
    order = place_order(customer, request.user, address, d.get("items"), d.get("payment_method"), d.get("coupon", ""),
                        d.get("notes", ""), d.get("delivery_mode", "ship"), gstin)
    if d.get("save_address") and request.user.is_authenticated and request.user.is_customer:
        from customers.models import Address

        Address.objects.get_or_create(customer=customer, line1=address["line1"], pincode=address["pincode"],
                                      defaults={"name": address["name"], "phone": phone, "area": address.get("area", ""),
                                                "city": address["city"], "state": address["state"]})
    SavedCart.objects.filter(customer=customer).delete()
    mine = request.session.get("my_orders") or []
    request.session["my_orders"] = (mine + [order.id])[-20:]
    if order.payment_method == "cod":
        from django.conf import settings

        from notifications.service import notify

        notify("order_placed", customer=customer, phone=order.phone, email=order.email,
               context={"order_no": order.number, "amount": order.total, "customer_name": order.name,
                        "payment_status": "Cash on delivery", "link": f"{settings.FRONTEND_URL}/track?ref={order.number}"})
    return Response(order_json(order), status=201)


def order_json(o, request=None):
    from payments.models import Payment

    pay = Payment.objects.filter(order=o).first()
    shipments = [{"courier": s.courier, "awb": s.awb, "status": s.status, "tracking_url": s.tracking_url}
                 for s in o.shipments_qs()]
    return {"id": o.id, "number": o.number, "status": o.status, "status_label": o.get_status_display(),
            "payment_method": o.payment_method, "payment_status": o.payment_status, "total": str(o.total),
            "subtotal": str(o.subtotal), "discount": str(o.discount), "shipping": str(o.shipping), "cod_fee": str(o.cod_fee),
            "name": o.name, "phone": o.phone, "email": o.email,
            "address": ", ".join(x for x in [o.line1, o.area, o.city, o.state, o.pincode] if x),
            "created_at": o.created_at, "delivery_mode": o.delivery_mode,
            "items": [{"name": i.name, "qty": i.qty, "price": str(i.price), "total": str(i.total), "product": i.product_id}
                      for i in o.items.all()],
            "payment": {"status": pay.status, "utr": pay.utr} if pay else None,
            "invoice_id": o.invoices.filter(status="final").values_list("id", flat=True).first(),
            "shipments": shipments, "timeline": [history_json(h) for h in get_history(o)]}


@api_view(["GET"])
@permission_classes([AllowAny])
def order_status(request, number):
    o = Order.objects.filter(number=number).first()
    if not o or not can_access_order(request, o):
        return Response({"detail": "Order not found."}, status=404)
    return Response(order_json(o, request))


# ---------------------------------------------------------------- admin
class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        exclude = ["order"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")

    class Meta:
        model = Order
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["number", "subtotal", "discount", "shipping", "total", "payment_status", "status",
                            "customer", "user", "payment_method", "stock_released", "cod_fee"]


class OrderViewSet(WorkflowMixin, GWModelViewSet):
    module = "orders"
    queryset = Order.objects.select_related("customer").prefetch_related("items")
    serializer_class = OrderSerializer
    search_fields = ["number", "name", "phone", "email", "items__sku"]
    filterset_fields = ["status", "payment_status", "payment_method", "delivery_mode", "customer"]
    date_filter_field = "created_at"
    scope_fields = ()
    notify_event = "order_status"
    action_permissions = {"make_invoice": "approve", "cancel": "approve", "detail_full": "view"}

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Orders are created from the storefront. Use New Bill for counter sales."}, status=405)

    def on_status_change(self, obj, old, new, data):
        if new == "cancelled":
            release_stock(obj, self.request.user, data.get("note", ""))
            obj.cancel_reason = (data.get("note") or "")[:255]

    @action(detail=True, methods=["get"], url_path="full")
    def detail_full(self, request, pk=None):
        o = self.get_object()
        data = order_json(o, request)
        data["payments"] = list(o.payments.values("id", "method", "amount", "status", "utr", "razorpay_payment_id",
                                                  "proof", "mode", "created_at", "refund_amount"))
        data["customer_id"] = o.customer_id
        data["gstin"] = o.gstin
        return Response(data)

    @action(detail=True, methods=["post"], url_path="make-invoice")
    def make_invoice(self, request, pk=None):
        """Create a GST invoice from an online order (stock already reduced at checkout)."""
        from billing.services import finalize, save_draft

        o = self.get_object()
        existing = o.invoices.exclude(status="cancelled").first()
        if existing:
            return Response({"id": existing.id, "number": existing.number})
        items = [{"product": i.product_id, "description": i.name, "qty": i.qty, "unit_price": i.price,
                  "gst_rate": i.gst_rate, "hsn_code": i.hsn_code, "warranty_months": i.warranty_months, "warranty_unit": i.warranty_unit} for i in o.items.all()]
        if o.shipping:
            items.append({"description": "Shipping charges", "qty": 1, "unit_price": o.shipping,
                          "gst_rate": request.data.get("shipping_gst_rate", 18), "hsn_code": "996812"})
        if o.discount:
            # spread order discount across first item for simplicity (shown as discount on bill)
            items[0]["discount_type"] = "amount"
            items[0]["discount_value"] = o.discount
        with transaction.atomic():
            inv = save_draft({"kind": request.data.get("kind", "gst"), "customer": o.customer_id, "customer_name": o.name,
                              "customer_phone": o.phone, "customer_email": o.email,
                              "customer_address": f"{o.line1}, {o.area}, {o.city}, {o.state} - {o.pincode}",
                              "customer_state": o.state, "customer_gstin": o.gstin, "order": o.id, "items": items},
                             request.user)
            pays = [{"mode": "online" if o.payment_method == "razorpay" else o.payment_method if o.payment_method in ("upi", "bank") else "cash",
                     "amount": inv.total, "reference": o.number}] if o.payment_status == "paid" else []
            finalize(inv, request.user, pays)
        audit_log(request, "invoice_from_order", o, module="orders", extra=inv.number)
        return Response({"id": inv.id, "number": inv.number})


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["used_count"]

    def validate_code(self, v):
        v = v.strip().upper()
        qs = Coupon.all_objects.filter(code__iexact=v)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Code already exists.")
        return v

    def validate(self, a):
        if a.get("type") == "percent" and a.get("value") and a["value"] > 100:
            raise serializers.ValidationError({"value": "Percentage cannot be more than 100."})
        return a


class CouponViewSet(GWModelViewSet):
    module = "coupons"
    queryset = Coupon.objects.prefetch_related("categories")
    serializer_class = CouponSerializer
    search_fields = ["code", "description"]
    filterset_fields = ["type", "is_active"]
    scope_fields = ()