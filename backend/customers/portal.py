"""Customer portal API (login with OTP). Every query is limited to the logged-in customer's own data."""
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from core.india import is_valid_gstin, is_valid_pin, normalize_phone, state_code_for
from core.models import Attachment
from core.numbering import next_code
from core.permissions import IsCustomerUser
from core.uploads import IMAGE_EXT, make_webp_thumb, validate_upload
from core.viewsets import add_history, get_history, history_json

from .models import Address, Customer, Wishlist
from .serializers import AddressSerializer


def me(request) -> Customer:
    c = getattr(request.user, "customer_profile", None)
    if not c:
        c = Customer.objects.create(phone=request.user.phone or normalize_phone(request.user.username[1:]), user=request.user,
                                    source="website")
    return c


def _attach(obj, files, user):
    from django.contrib.contenttypes.models import ContentType

    ct = ContentType.objects.get_for_model(obj.__class__)
    for f in files[:6]:
        validate_upload(f, IMAGE_EXT)
        a = Attachment(content_type=ct, object_id=obj.pk, file=f, uploaded_by=user, stage="customer")
        a.thumb = make_webp_thumb(f)
        a.save()


@api_view(["GET", "PATCH"])
@permission_classes([IsCustomerUser])
def profile(request):
    c = me(request)
    if request.method == "PATCH":
        d = request.data
        for f in ("name", "email", "address_line1", "area", "city", "state", "pincode", "business_name", "customer_type",
                  "preferred_language"):
            if f in d:
                setattr(c, f, str(d[f])[:255])
        for f in ("sms_opt_in", "whatsapp_opt_in"):
            if f in d:
                setattr(c, f, bool(d[f]))
        if "gstin" in d:
            g = (d["gstin"] or "").strip().upper()
            if g and not is_valid_gstin(g):
                return Response({"detail": "GSTIN is not valid.", "errors": {"gstin": "Invalid"}}, status=400)
            c.gstin = g
        if c.pincode and not is_valid_pin(c.pincode):
            return Response({"detail": "Enter a valid PIN code."}, status=400)
        c.state_code = c.gstin[:2] if c.gstin else state_code_for(c.state)
        if c.name and c.address_line1 and c.city:
            c.status = Customer.Status.COMPLETED
        c.save()
        if c.user:
            c.user.first_name = c.name[:150]
            c.user.email = c.email
            c.user.save(update_fields=["first_name", "email"])
    return Response({k: getattr(c, k) for k in ("id", "name", "phone", "email", "address_line1", "area", "city", "state",
                                                  "pincode", "customer_type", "business_name", "gstin", "status",
                                                  "sms_opt_in", "whatsapp_opt_in", "preferred_language")})


@api_view(["GET", "POST"])
@permission_classes([IsCustomerUser])
def addresses(request):
    c = me(request)
    if request.method == "POST":
        ser = AddressSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if ser.validated_data.get("is_default"):
            c.addresses.update(is_default=False)
        ser.save(customer=c)
    return Response(AddressSerializer(c.addresses.all(), many=True).data)


@api_view(["PUT", "DELETE"])
@permission_classes([IsCustomerUser])
def address_detail(request, pk):
    c = me(request)
    a = get_object_or_404(Address, pk=pk, customer=c)
    if request.method == "DELETE":
        a.delete()
        return Response(status=204)
    ser = AddressSerializer(a, data=request.data)
    ser.is_valid(raise_exception=True)
    if ser.validated_data.get("is_default"):
        c.addresses.update(is_default=False)
    ser.save()
    return Response(ser.data)


@api_view(["GET", "POST"])
@permission_classes([IsCustomerUser])
def wishlist(request):
    from catalog.models import Product
    from catalog.public_views import _cards, public_products

    c = me(request)
    if request.method == "POST":
        p = get_object_or_404(Product, pk=request.data.get("product"))
        if request.data.get("remove"):
            Wishlist.objects.filter(customer=c, product=p).delete()
        else:
            Wishlist.objects.get_or_create(customer=c, product=p)
    ids = list(c.wishlist.values_list("product_id", flat=True))
    return Response(_cards(request, public_products().filter(id__in=ids)))


def _offer_link(kind, obj):
    """Same signed link the SMS / email carries, so the customer can answer from My account."""
    if obj.status != "offer_sent":
        return ""
    from django.core import signing

    return f"/offer/{kind}/{signing.dumps({'k': kind, 'id': obj.pk}, salt='offer')}"


@api_view(["GET"])
@permission_classes([IsCustomerUser])
def overview(request):
    from billing.models import Invoice, WarrantyRecord
    from buyback.models import SellRequest
    from cart_orders.models import Order
    from repairs.models import RepairJob
    from returns_mgmt.models import ReturnRequest
    from upgrades.models import ExchangeRequest

    c = me(request)
    return Response({
        "orders": list(Order.objects.filter(customer=c).values("id", "number", "status", "payment_status", "total", "created_at")[:50]),
        "invoices": list(Invoice.objects.filter(customer=c, status__in=["final", "cancelled"]).values(
            "id", "number", "date", "total", "balance_due", "status", "kind")[:50]),
        "repairs": [{"id": r.id, "job_no": r.job_no, "product": r.product_name, "status": r.status, "status_label": r.get_status_display(),
                     "expected": r.expected_completion_date, "message": r.public_message_for(r.status), "created_at": r.created_at}
                    for r in RepairJob.objects.filter(customer=c)[:50]],
        "returns": [{"id": r.id, "ref": r.rma_no, "product": r.product_name, "status": r.status, "status_label": r.get_status_display(),
                     "message": r.public_message_for(r.status), "created_at": r.created_at} for r in ReturnRequest.objects.filter(customer=c)[:50]],
        "exchanges": [{"id": r.id, "ref": r.ex_no, "old": r.old_device, "status": r.status, "status_label": r.get_status_display(),
                       "offered_value": r.offered_value, "message": r.public_message_for(r.status),
                       "offer_link": _offer_link("exchange", r)} for r in ExchangeRequest.objects.filter(customer=c)[:50]],
        "sell_requests": [{"id": r.id, "ref": r.sr_no, "item": r.item_name, "status": r.status, "status_label": r.get_status_display(),
                           "offer_price": r.offer_price, "message": r.public_message_for(r.status),
                           "offer_link": _offer_link("sell", r)} for r in SellRequest.objects.filter(customer=c)[:50]],
        "warranties": list(WarrantyRecord.objects.filter(customer=c, void=False).values("product_name", "serial", "start_date", "end_date")[:50]),
    })


@api_view(["GET"])
@permission_classes([IsCustomerUser])
def invoice_pdf(request, pk):
    from billing.models import Invoice
    from billing.pdf import invoice_pdf_bytes

    inv = get_object_or_404(Invoice, pk=pk, customer=me(request), status__in=["final", "cancelled"])
    resp = HttpResponse(invoice_pdf_bytes(inv), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{inv.number.replace("/", "-")}.pdf"'
    return resp


@api_view(["GET"])
@permission_classes([IsCustomerUser])
def purchases(request):
    """Past bill / order lines – used to pick an item for return or exchange."""
    from billing.models import InvoiceItem
    from cart_orders.models import OrderItem

    c = me(request)
    return Response({
        "invoice_items": [{"id": i.id, "ref": i.invoice.number, "date": i.invoice.date, "name": i.description, "serial": i.serial,
                           "qty": str(i.qty - i.returned_qty), "amount": str(i.total)}
                          for i in InvoiceItem.objects.filter(invoice__customer=c, invoice__status="final").select_related("invoice")[:100]],
        "order_items": [{"id": i.id, "ref": i.order.number, "date": i.order.created_at.date(), "name": i.name, "qty": i.qty,
                         "amount": str(i.total)} for i in OrderItem.objects.filter(order__customer=c, order__status__in=["delivered", "shipped"]).select_related("order")[:100]],
    })


class RepairRequestSerializer(serializers.Serializer):
    product_name = serializers.CharField(max_length=200)
    brand = serializers.CharField(max_length=80, required=False, allow_blank=True)
    model = serializers.CharField(max_length=120, required=False, allow_blank=True)
    serial = serializers.CharField(max_length=80, required=False, allow_blank=True)
    problem = serializers.CharField(max_length=255)
    complaint = serializers.CharField(required=False, allow_blank=True)
    intake_mode = serializers.ChoiceField(choices=["drop", "pickup"], default="drop")


@api_view(["POST"])
@permission_classes([IsCustomerUser])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def request_repair(request):
    from repairs.models import RepairJob
    from repairs.views import check_warranty

    c = me(request)
    ser = RepairRequestSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    w = check_warranty(c, d.get("serial", ""), d["product_name"])
    with transaction.atomic():
        job = RepairJob.objects.create(job_no=next_code("RJ", 6), customer=c, status="requested", warranty_status=w["status"],
                                       warranty_until=w["until"], invoice_id=w["invoice"], **d)
        _attach(job, request.FILES.getlist("photos"), request.user)
        add_history(job, "requested", None, public_message=job.public_message_for("requested"))
    return Response({"ref": job.job_no, "id": job.id}, status=201)


@api_view(["POST"])
@permission_classes([IsCustomerUser])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def request_return(request):
    from billing.models import InvoiceItem
    from cart_orders.models import OrderItem
    from returns_mgmt.models import ReturnRequest

    c = me(request)
    d = request.data
    ii = InvoiceItem.objects.filter(pk=d.get("invoice_item"), invoice__customer=c, invoice__status="final").select_related("invoice", "product").first()
    oi = OrderItem.objects.filter(pk=d.get("order_item"), order__customer=c).select_related("order", "product").first()
    if not ii and not oi:
        return Response({"detail": "Choose the item you want to return."}, status=400)
    reason = d.get("reason")
    if reason not in dict(ReturnRequest.REASONS):
        return Response({"detail": "Choose a reason."}, status=400)
    try:
        qty = max(1, int(d.get("qty") or 1))
    except ValueError:
        qty = 1
    with transaction.atomic():
        r = ReturnRequest(rma_no=next_code("RT", 6), customer=c, reason=reason, qty=qty, source="portal",
                          description=(d.get("description") or "")[:3000], condition=(d.get("condition") or "")[:120],
                          refund_method=d.get("refund_method") if d.get("refund_method") in dict(ReturnRequest.REFUND_METHODS) else "original",
                          upi_or_bank_details=(d.get("upi_or_bank_details") or "")[:255])
        if ii:
            if qty > ii.qty - ii.returned_qty:
                return Response({"detail": "Quantity is more than purchased."}, status=400)
            r.invoice, r.invoice_item, r.product, r.product_name = ii.invoice, ii, ii.product, ii.description
            r.sku, r.serial, r.purchase_date = (ii.product.sku if ii.product_id else ""), ii.serial, ii.invoice.date
            r.amount = round(ii.total / ii.qty * qty, 2)
        else:
            r.order, r.order_item, r.product, r.product_name = oi.order, oi, oi.product, oi.name
            r.sku, r.purchase_date, r.amount = oi.sku, oi.order.created_at.date(), oi.price * qty
        r.save()
        _attach(r, request.FILES.getlist("photos"), request.user)
        add_history(r, "requested", None, public_message=r.public_message_for("requested"))
    return Response({"ref": r.rma_no, "id": r.id}, status=201)


@api_view(["POST"])
@permission_classes([IsCustomerUser])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def request_exchange(request):
    from catalog.models import Product
    from upgrades.models import ExchangeRequest

    c = me(request)
    d = request.data
    if not (d.get("old_device") or "").strip():
        return Response({"detail": "Tell us which device you have."}, status=400)
    target = Product.objects.filter(pk=d.get("target_product"), is_active=True).first()
    with transaction.atomic():
        ex = ExchangeRequest.objects.create(
            ex_no=next_code("EX", 6), customer=c, old_device=d["old_device"][:200], old_serial=(d.get("old_serial") or "")[:80],
            old_condition=(d.get("old_condition") or "")[:200], old_accessories=(d.get("old_accessories") or "")[:200],
            old_purchase_year=(d.get("old_purchase_year") or "")[:10], target_product=target,
            target_description=(d.get("target_description") or "")[:200], source="portal",
            customer_expectation=d.get("customer_expectation") or None, pickup_needed=str(d.get("pickup_needed")).lower() == "true")
        _attach(ex, request.FILES.getlist("photos"), request.user)
        add_history(ex, "requested", None, public_message=ex.public_message_for("requested"))
    return Response({"ref": ex.ex_no, "id": ex.id}, status=201)


@api_view(["POST"])
@permission_classes([IsCustomerUser])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def request_sell(request):
    from buyback.models import SellRequest
    from catalog.models import Category

    c = me(request)
    d = request.data
    if not (d.get("item_name") or "").strip():
        return Response({"detail": "Item name is required."}, status=400)
    photos = request.FILES.getlist("photos")
    if not photos:
        return Response({"detail": "Please add at least one photo of the item."}, status=400)
    with transaction.atomic():
        s = SellRequest.objects.create(
            sr_no=next_code("SL", 6), customer=c, item_name=d["item_name"][:200],
            category=Category.objects.filter(pk=d.get("category")).first() if d.get("category") else None,
            brand=(d.get("brand") or "")[:80], model=(d.get("model") or "")[:120], serial=(d.get("serial") or "")[:80],
            condition=d.get("condition") if d.get("condition") in ("like_new", "good", "fair", "faulty") else "good",
            accessories=(d.get("accessories") or "")[:200], has_bill=str(d.get("has_bill")).lower() == "true",
            description=(d.get("description") or "")[:3000], expected_price=d.get("expected_price") or None,
            pickup_needed=str(d.get("pickup_needed")).lower() == "true", source="website")
        _attach(s, photos, request.user)
        add_history(s, "submitted", None, public_message=s.public_message_for("submitted"))
    return Response({"ref": s.sr_no, "id": s.id}, status=201)


@api_view(["GET"])
@permission_classes([IsCustomerUser])
def item_timeline(request, kind, pk):
    from django.apps import apps

    label = {"repair": "repairs.RepairJob", "return": "returns_mgmt.ReturnRequest", "exchange": "upgrades.ExchangeRequest",
             "sell": "buyback.SellRequest", "order": "cart_orders.Order"}.get(kind)
    if not label:
        return Response({"detail": "Unknown."}, status=404)
    obj = get_object_or_404(apps.get_model(label), pk=pk, customer=me(request))
    return Response([{**history_json(h), "by": ""} for h in get_history(obj) if h.public_message])