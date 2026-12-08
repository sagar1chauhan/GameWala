from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError

from core.viewsets import add_history

from .models import Shipment, ShipmentEvent
from .provider import ShiprocketError, provider

PUBLIC_TEXT = {"pickup_scheduled": "Pickup scheduled", "picked_up": "Picked up", "in_transit": "In transit",
               "out_for_delivery": "Out for delivery", "delivered": "Delivered", "rto": "Returned to shop",
               "cancelled": "Shipment cancelled"}


def _ref(obj):
    for f in ("number", "job_no", "rma_no", "ex_no", "sr_no"):
        if getattr(obj, f, None):
            return getattr(obj, f)
    return str(obj.pk)


def draft_shipment(obj, direction="forward", user=None, **overrides):
    """Create a shipment draft from an order / repair / return / exchange / sell request."""
    ct = ContentType.objects.get_for_model(obj.__class__)
    existing = Shipment.objects.filter(content_type=ct, object_id=obj.pk, direction=direction).exclude(
        status__in=["cancelled", "failed", "delivered"]).first()
    if existing:
        return existing
    if hasattr(obj, "line1"):  # order
        addr = {"name": obj.name, "phone": obj.phone, "address": f"{obj.line1}, {obj.area}".strip(", "), "city": obj.city,
                "state": obj.state, "pincode": obj.pincode}
        items = [{"name": i.name, "sku": i.sku, "qty": i.qty, "price": str(i.price)} for i in obj.items.all()]
        value = obj.total
        cod = obj.total if obj.payment_method == "cod" and obj.payment_status != "paid" else 0
        weight = sum(float(i.product.weight_kg) * i.qty for i in obj.items.all() if i.product_id) or 1
    else:
        c = obj.customer
        addr = {"name": c.name or "Customer", "phone": c.phone, "address": f"{c.address_line1}, {c.area}".strip(", "),
                "city": c.city, "state": c.state, "pincode": c.pincode}
        name = getattr(obj, "product_name", None) or getattr(obj, "old_device", None) or getattr(obj, "item_name", "Item")
        items = [{"name": name, "sku": getattr(obj, "sku", "") or _ref(obj), "qty": 1, "price": "0"}]
        value, cod, weight = 0, 0, 1.5
    addr.update({k: v for k, v in overrides.items() if k in addr})
    sh = Shipment.objects.create(content_type=ct, object_id=obj.pk, ref=_ref(obj), direction=direction,
                                 status="awaiting_confirmation", items=items, declared_value=value, cod_amount=cod,
                                 weight_kg=round(weight, 2), created_by=user if user and user.is_authenticated else None, **addr)
    return sh


def book(sh, user=None):
    if sh.status not in ("awaiting_confirmation", "confirmed", "failed", "draft"):
        raise ValidationError({"detail": "Shipment is already booked."})
    if not sh.admin_confirmed_at:
        raise ValidationError({"detail": "Admin must confirm the shipment before booking."})
    if not sh.client_confirmed:
        raise ValidationError({"detail": "Client confirmation is pending. Tick 'client confirmed' after confirming with the customer."})
    prov, mode = provider()
    sh.mode = mode  # set before the call: a failed LIVE attempt may already have created the order in Shiprocket
    try:
        new_status = prov.create(sh)
    except ShiprocketError as e:
        sh.status, sh.last_error = "failed", str(e)
        sh.save()
        raise ValidationError({"detail": f"Shiprocket error: {e}"})
    sh.last_error = ""
    set_status(sh, new_status, "Shipment booked" + (f" – AWB {sh.awb}" if sh.awb else ""))
    return sh


def set_status(sh, status, description="", location="", at=None, raw=None, create_event=True):
    with transaction.atomic():
        sh.status = status
        sh.save()
        if create_event:
            ShipmentEvent.objects.create(shipment=sh, status=status, description=description[:255], location=location[:120],
                                         at=at or timezone.now(), raw=raw or {})
        target = sh.target
        if target is not None and status in PUBLIC_TEXT:
            add_history(target, getattr(target, "status", status), None, note=f"Shipment {sh.awb}: {status}",
                        public_message=f"{'Pickup' if sh.direction == 'reverse' else 'Delivery'}: {PUBLIC_TEXT[status]}"
                                       + (f" (AWB {sh.awb}, {sh.courier})" if sh.awb else ""))
            # move orders along automatically
            from cart_orders.models import Order

            if isinstance(target, Order) and sh.direction == "forward":
                mapping = {"picked_up": "shipped", "in_transit": "shipped", "out_for_delivery": "out_for_delivery",
                           "delivered": "delivered"}
                new = mapping.get(status)
                if new and target.status != new:
                    target.status = new
                    target.save(update_fields=["status"])
                    from notifications.service import notify_customer_status

                    notify_customer_status("order_status", target, new)


def refresh(sh):
    if not sh.awb or sh.status in ("delivered", "cancelled", "rto"):
        return sh
    prov, _ = provider()
    try:
        status, events = prov.track(sh)
    except ShiprocketError as e:
        sh.last_error = str(e)
        sh.save(update_fields=["last_error"])
        return sh
    known = {(d, a.isoformat() if a else "") for d, a in sh.events.values_list("description", "at")}
    for ev in events:
        at = (parse_datetime(str(ev.get("at"))) if ev.get("at") else None) or timezone.now()
        if timezone.is_naive(at):
            at = timezone.make_aware(at)
        if (ev.get("description", ""), at.isoformat()) not in known:
            ShipmentEvent.objects.create(shipment=sh, status=str(ev.get("status", ""))[:40],
                                         description=str(ev.get("description", ""))[:255],
                                         location=str(ev.get("location", ""))[:120], at=at)
    if status and status != sh.status:
        last = events[-1] if events else {}
        set_status(sh, status, last.get("description", ""), last.get("location", ""), create_event=False)
    return sh