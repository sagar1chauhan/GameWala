"""Public tracking page API: reference + mobile, verified by OTP (or the logged-in owner)."""
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.otp import is_verified
from core.india import normalize_phone
from core.throttles import PublicThrottle
from core.viewsets import get_history

PREFIX = {"GWO": ("cart_orders.Order", "number"), "RJ": ("repairs.RepairJob", "job_no"),
          "RT": ("returns_mgmt.ReturnRequest", "rma_no"), "EX": ("upgrades.ExchangeRequest", "ex_no"),
          "SL": ("buyback.SellRequest", "sr_no")}


def find(ref):
    from django.apps import apps

    ref = (ref or "").strip().upper()
    p = ref.split("-")[0]
    if p not in PREFIX:
        return None
    label, field = PREFIX[p]
    return apps.get_model(label).objects.filter(**{field: ref}).select_related("customer").first()


def owner_phone(obj):
    if hasattr(obj, "phone") and getattr(obj, "line1", None) is not None:
        return obj.phone
    return obj.customer.phone if obj.customer_id else ""


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicThrottle])
def track(request):
    ref = request.data.get("ref", "")
    phone = normalize_phone(request.data.get("phone", ""))
    obj = find(ref)
    if not obj or not phone or owner_phone(obj) != phone:
        return Response({"detail": "No record found for this ID and mobile number."}, status=404)
    u = request.user
    own = u.is_authenticated and u.is_customer and getattr(u, "customer_profile", None) and obj.customer_id == u.customer_profile.id
    if not own and not is_verified(request, "track", phone):
        return Response({"needs_otp": True, "detail": "Verify with the OTP sent to your mobile."}, status=401)
    timeline = [{"status": h.status, "message": h.public_message, "at": h.created_at}
                for h in get_history(obj) if h.public_message]
    data = {"ref": ref.upper(), "status": obj.status, "status_label": obj.get_status_display(), "timeline": timeline,
            "message": obj.public_message_for(obj.status) if hasattr(obj, "public_message_for") else ""}
    name = getattr(obj, "product_name", None) or getattr(obj, "old_device", None) or getattr(obj, "item_name", None)
    if not name and hasattr(obj, "items"):
        name = ", ".join(i.name for i in obj.items.all()[:3])
    data["item"] = name or ""
    if hasattr(obj, "expected_completion_date") and obj.expected_completion_date:
        data["expected_date"] = obj.expected_completion_date
    from django.contrib.contenttypes.models import ContentType

    from shipping.models import Shipment

    shipments = Shipment.objects.filter(content_type=ContentType.objects.get_for_model(obj.__class__), object_id=obj.pk) \
        .exclude(status__in=["draft", "awaiting_confirmation", "cancelled"]).prefetch_related("events")
    data["shipments"] = [{"direction": s.direction, "courier": s.courier, "awb": s.awb, "status": s.status,
                          "tracking_url": s.tracking_url,
                          "events": [{"status": e.status, "description": e.description, "location": e.location, "at": e.at}
                                     for e in s.events.all()]} for s in shipments]
    if obj.status in ("ready_for_pickup",):
        from site_settings.service import get_setting

        b = get_setting("business")
        data["pickup_note"] = f"Please collect from {b['shop_name']}, {b['address_line1']}, {b['address_line2']}, {b['city']}. {b['business_hours']}"
    return Response(data)
