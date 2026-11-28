"""Trash / Recycle Bin across every soft-deletable model."""
from django.apps import apps
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from audit.service import audit_log
from core.permissions import IsStaffUser, has_perm, is_super_admin

# key: (model label, rbac module, search fields)
TRASH_MODELS = {
    "customer": ("customers.Customer", "customers", ["name", "phone", "email"]),
    "product": ("catalog.Product", "catalog", ["name", "sku"]),
    "category": ("catalog.Category", "catalog", ["name"]),
    "brand": ("catalog.Brand", "catalog", ["name"]),
    "supplier": ("catalog.Supplier", "inventory", ["name", "phone"]),
    "invoice": ("billing.Invoice", "billing", ["number", "customer_name", "customer_phone"]),
    "order": ("cart_orders.Order", "orders", ["number", "name", "phone"]),
    "coupon": ("cart_orders.Coupon", "coupons", ["code"]),
    "repair": ("repairs.RepairJob", "repairs", ["job_no", "product_name", "serial"]),
    "return": ("returns_mgmt.ReturnRequest", "returns", ["rma_no", "product_name"]),
    "exchange": ("upgrades.ExchangeRequest", "exchanges", ["ex_no", "old_device"]),
    "sell_request": ("buyback.SellRequest", "buyback", ["sr_no", "item_name"]),
    "lead": ("crm.Lead", "crm", ["name", "phone"]),
    "banner": ("cms.Banner", "cms", ["title"]),
    "page": ("cms.Page", "cms", ["title", "slug"]),
    "leave": ("hrm.LeaveRequest", "leave", ["reason"]),
    "employee": ("hrm.Employee", "hrm", ["employee_code", "designation"]),
    "device": ("attendance.Device", "attendance", ["name", "ip"]),
    "campaign": ("whatsapp.Campaign", "whatsapp", ["name"]),
    "staff": ("accounts.User", "staff", ["username", "first_name", "last_name", "phone"]),
}


def _row(key, obj):
    by = obj.deleted_by
    return {"type": key, "id": obj.pk, "label": str(obj)[:200], "deleted_at": obj.deleted_at,
            "deleted_by": (by.get_full_name() or by.username) if by else "", "reason": obj.delete_reason}


def _manager(model):
    return getattr(model, "all_objects", None) or model._base_manager


@api_view(["GET"])
@permission_classes([IsStaffUser])
def trash_list(request):
    if not has_perm(request.user, "trash", "view"):
        return Response({"detail": "Not allowed."}, status=403)
    want = request.query_params.get("type")
    q = (request.query_params.get("q") or "").strip()
    page = max(int(request.query_params.get("page", 1) or 1), 1)
    size = 25
    rows = []
    for key, (label, module, fields) in TRASH_MODELS.items():
        if want and want != key:
            continue
        if not has_perm(request.user, module, "view"):
            continue
        model = apps.get_model(label)
        qs = _manager(model).filter(deleted_at__isnull=False).select_related("deleted_by")
        if label == "accounts.User":
            qs = qs.filter(is_customer=False)
        if q:
            cond = Q()
            for f in fields:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        rows += [_row(key, o) for o in qs.order_by("-deleted_at")[:500]]
    rows.sort(key=lambda r: r["deleted_at"], reverse=True)
    total = len(rows)
    return Response({"count": total, "page": page, "pages": max((total + size - 1) // size, 1),
                     "results": rows[(page - 1) * size: page * size],
                     "types": [{"key": k, "module": v[1]} for k, v in TRASH_MODELS.items()]})


def _get(key, pk):
    label, module, _ = TRASH_MODELS[key]
    model = apps.get_model(label)
    return _manager(model).filter(pk=pk, deleted_at__isnull=False).first(), module


@api_view(["POST"])
@permission_classes([IsStaffUser])
def trash_restore(request, key, pk):
    if key not in TRASH_MODELS:
        return Response({"detail": "Unknown type."}, status=404)
    obj, module = _get(key, pk)
    if not obj:
        return Response({"detail": "Not found in trash."}, status=404)
    if not (has_perm(request.user, module, "restore") and has_perm(request.user, "trash", "restore")):
        return Response({"detail": "You cannot restore this."}, status=403)
    try:
        obj.restore()
    except IntegrityError:
        return Response({"detail": "Cannot restore – an active record with the same unique value exists."}, status=409)
    audit_log(request, "restore", obj, module=module)
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([IsStaffUser])
def trash_purge(request, key, pk):
    """Permanent delete – Super Admin only, typed confirmation."""
    if not is_super_admin(request.user):
        return Response({"detail": "Only Super Admin can delete permanently."}, status=403)
    if key not in TRASH_MODELS:
        return Response({"detail": "Unknown type."}, status=404)
    if (request.data.get("confirm") or "") != "DELETE":
        return Response({"detail": 'Type DELETE to confirm permanent deletion.'}, status=400)
    obj, module = _get(key, pk)
    if not obj:
        return Response({"detail": "Not found in trash."}, status=404)
    label = str(obj)
    try:
        with transaction.atomic():
            obj.hard_delete()
    except (ProtectedError, IntegrityError):
        return Response({"detail": "This record is still referenced by other data (e.g. bills). It can stay in trash."},
                        status=409)
    audit_log(request, "purge", None, module=module, extra=f"{key} #{pk} {label}")
    return Response({"ok": True})
