from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from billing.calc import q2
from core.numbering import next_code
from site_settings.service import get_setting

from .models import Coupon, Order, OrderItem


def coupon_discount(coupon, lines, subtotal, customer=None):
    now = timezone.now()
    if not coupon or not coupon.is_active:
        raise ValidationError({"coupon": "Coupon is not valid."})
    if (coupon.starts_at and coupon.starts_at > now) or (coupon.ends_at and coupon.ends_at < now):
        raise ValidationError({"coupon": "Coupon is not active right now."})
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise ValidationError({"coupon": "Coupon usage limit reached."})
    if subtotal < coupon.min_order:
        raise ValidationError({"coupon": f"Minimum order ₹{coupon.min_order} for this coupon."})
    if customer is not None and coupon.per_customer_limit:
        used = Order.objects.filter(customer=customer, coupon_code__iexact=coupon.code).exclude(status="cancelled").count()
        if used >= coupon.per_customer_limit:
            raise ValidationError({"coupon": "You have already used this coupon."})
    cat_ids = set()
    for c in coupon.categories.all():
        cat_ids |= c.descendant_ids()
    eligible = [ln for ln in lines if not cat_ids or ln["product"].category_id in cat_ids]
    base = sum((ln["total"] for ln in eligible), Decimal("0"))
    if coupon.type == "percent":
        d = q2(base * coupon.value / 100)
    elif coupon.type == "flat":
        d = min(coupon.value, base)
    elif coupon.type == "bogo":
        # cheapest unit free for every 2 eligible units
        units = sorted([ln["price"] for ln in eligible for _ in range(ln["qty"])])
        d = sum(units[: len(units) // 2], Decimal("0"))
    else:
        d = Decimal("0")
    if coupon.max_discount:
        d = min(d, coupon.max_discount)
    return q2(d), coupon.type == "free_shipping"


def build_quote(items, coupon_code="", payment_method="", delivery_mode="ship", customer=None):
    from catalog.models import Product, ProductVariant

    store = get_setting("store")
    lines, errors = [], []
    for it in items or []:
        p = Product.objects.filter(pk=it.get("product"), is_active=True).select_related("category").first()
        if not p:
            errors.append("A product in your cart is no longer available.")
            continue
        qty = max(1, min(int(it.get("qty") or 1), 20))
        v = None
        price = p.price
        if it.get("variant"):
            v = ProductVariant.objects.filter(pk=it["variant"], product=p, is_active=True).first()
            if v:
                price = v.price
        stock = v.stock_qty if v else p.stock_qty
        if stock < qty:
            errors.append(f"Only {max(stock, 0)} left of {p.name}.")
            qty = max(stock, 0)
            if qty == 0:
                continue
        lines.append({"product": p, "variant": v, "qty": qty, "price": price, "total": q2(price * qty)})
    subtotal = sum((ln["total"] for ln in lines), Decimal("0"))
    discount, free_ship = Decimal("0"), False
    coupon = None
    if coupon_code:
        coupon = Coupon.objects.filter(code__iexact=coupon_code.strip()).first()
        try:
            discount, free_ship = coupon_discount(coupon, lines, subtotal, customer)
        except ValidationError as e:
            errors.append(str(e.detail.get("coupon")[0] if isinstance(e.detail, dict) else e.detail))
            coupon = None
    shipping = Decimal("0")
    if delivery_mode == "ship" and lines:
        if not free_ship and subtotal - discount < Decimal(str(store.get("free_shipping_above") or 0)):
            shipping = Decimal(str(store.get("flat_shipping") or 0))
    cod_fee = Decimal(str(store.get("cod_fee") or 0)) if payment_method == "cod" else Decimal("0")
    total = q2(subtotal - discount + shipping + cod_fee)
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "shipping": shipping, "cod_fee": cod_fee,
            "total": total, "coupon": coupon, "errors": errors}


def quote_json(q, request=None):
    from catalog.serializers import PublicProductCardSerializer

    return {"items": [{"product": PublicProductCardSerializer(ln["product"], context={"request": request}).data,
                       "variant": ln["variant"].id if ln["variant"] else None,
                       "variant_name": ln["variant"].name if ln["variant"] else "", "qty": ln["qty"],
                       "price": str(ln["price"]), "total": str(ln["total"])} for ln in q["lines"]],
            "subtotal": str(q["subtotal"]), "discount": str(q["discount"]), "shipping": str(q["shipping"]),
            "cod_fee": str(q["cod_fee"]), "total": str(q["total"]), "coupon": q["coupon"].code if q["coupon"] else "",
            "errors": q["errors"]}


def place_order(customer, user, address, items, payment_method, coupon_code="", notes="", delivery_mode="ship", gstin=""):
    from catalog.stock import adjust_stock

    store = get_setting("store")
    allowed = {"razorpay": store.get("razorpay_enabled"), "upi": store.get("manual_upi_enabled"),
               "bank": store.get("bank_transfer_enabled"), "cod": store.get("cod_enabled")}
    if not allowed.get(payment_method):
        raise ValidationError({"payment_method": "This payment method is not available."})
    q = build_quote(items, coupon_code, payment_method, delivery_mode, customer)
    if q["errors"]:
        raise ValidationError({"detail": " ".join(q["errors"])})
    if not q["lines"]:
        raise ValidationError({"detail": "Your cart is empty."})
    if payment_method == "cod" and q["total"] > Decimal(str(store.get("cod_max_order") or 0)):
        raise ValidationError({"payment_method": f"COD is available up to ₹{store.get('cod_max_order')}."})
    with transaction.atomic():
        order = Order.objects.create(
            number=next_code("GWO", 6), customer=customer, user=user if (user and user.is_authenticated) else None,
            status=Order.Status.PLACED if payment_method == "cod" else Order.Status.PENDING_PAYMENT,
            payment_method=payment_method, payment_status="cod" if payment_method == "cod" else "pending",
            name=address["name"], phone=address["phone"], email=address.get("email", ""), line1=address["line1"],
            area=address.get("area", ""), city=address["city"], state=address["state"], pincode=address["pincode"],
            gstin=gstin, subtotal=q["subtotal"], discount=q["discount"], shipping=q["shipping"], cod_fee=q["cod_fee"],
            total=q["total"], coupon_code=q["coupon"].code if q["coupon"] else "", notes=notes[:1000],
            delivery_mode=delivery_mode)
        for ln in q["lines"]:
            p = ln["product"]
            OrderItem.objects.create(order=order, product=p, variant=ln["variant"],
                                     name=p.name + (f" – {ln['variant'].name}" if ln["variant"] else ""),
                                     sku=ln["variant"].sku if ln["variant"] else p.sku, price=ln["price"], qty=ln["qty"],
                                     total=ln["total"], gst_rate=p.effective_gst_rate(), hsn_code=p.effective_hsn(),
                                     warranty_months=p.warranty_months, warranty_unit=p.warranty_unit)
            adjust_stock(p.id, -ln["qty"], "order", order.number, variant_id=ln["variant"].id if ln["variant"] else None)
        if q["coupon"]:
            Coupon.objects.filter(pk=q["coupon"].pk).update(used_count=q["coupon"].used_count + 1)
        from core.viewsets import add_history

        add_history(order, order.status, user, public_message=order.public_message_for("placed") or "Order received.")
    return order


def release_stock(order, user=None, reason=""):
    from catalog.stock import adjust_stock

    if order.stock_released:
        return
    for it in order.items.all():
        if it.product_id:
            adjust_stock(it.product_id, it.qty, "cancel", order.number, note=reason,
                         variant_id=it.variant_id, user=user)
    order.stock_released = True
    order.save(update_fields=["stock_released"])


def mark_paid(order, user=None, note=""):
    from core.viewsets import add_history

    order.payment_status = "paid"
    if order.status == Order.Status.PENDING_PAYMENT:
        order.status = Order.Status.PLACED
    order.save(update_fields=["payment_status", "status"])
    add_history(order, order.status, user, note=note or "Payment received", public_message="Payment received. Your order is placed.")
    from notifications.service import notify

    from django.conf import settings

    notify("order_placed", customer=order.customer, phone=order.phone, email=order.email,
           context={"order_no": order.number, "amount": order.total, "customer_name": order.name,
                    "payment_status": "Paid", "link": f"{settings.FRONTEND_URL}/track?ref={order.number}"},
           related=f"cart_orders.Order:{order.pk}")