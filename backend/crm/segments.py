"""Audience segments used by WhatsApp campaigns and CRM lists."""
from datetime import timedelta

from django.db.models import Max, Q
from django.utils import timezone

SEGMENTS = [
    {"code": "all", "label": "All customers"},
    {"code": "opted_in", "label": "WhatsApp opted-in"},
    {"code": "bought_category", "label": "Bought from a category", "param": "category_slug"},
    {"code": "bought_platform", "label": "Bought a platform (e.g. PS5)", "param": "platform"},
    {"code": "repair_customers", "label": "Repair customers"},
    {"code": "inactive_90", "label": "Inactive for 90 days"},
    {"code": "tag", "label": "Has tag", "param": "tag"},
    {"code": "city", "label": "City", "param": "city"},
    {"code": "birthday_month", "label": "Birthday this month"},
    {"code": "business", "label": "Business (GST) customers"},
]


def segment_queryset(code, params=None):
    from customers.models import Customer

    params = params or {}
    qs = Customer.objects.all()
    if code == "opted_in":
        qs = qs.filter(whatsapp_opt_in=True)
    elif code == "bought_category":
        from catalog.models import Category

        cat = Category.objects.filter(slug=params.get("category_slug")).first()
        ids = cat.descendant_ids() if cat else []
        qs = qs.filter(Q(invoices__items__product__category_id__in=ids) | Q(orders__items__product__category_id__in=ids))
    elif code == "bought_platform":
        p = params.get("platform", "")
        qs = qs.filter(Q(invoices__items__product__platform__iexact=p) | Q(orders__items__product__platform__iexact=p))
    elif code == "repair_customers":
        qs = qs.filter(repairs__isnull=False)
    elif code == "inactive_90":
        cutoff = timezone.now() - timedelta(days=90)
        qs = qs.annotate(last_bill=Max("invoices__created_at"), last_order=Max("orders__created_at")).filter(
            Q(last_bill__lt=cutoff) | Q(last_bill__isnull=True)).filter(Q(last_order__lt=cutoff) | Q(last_order__isnull=True))
    elif code == "tag":
        qs = qs.filter(tags__name=params.get("tag", ""))
    elif code == "city":
        qs = qs.filter(city__iexact=params.get("city", ""))
    elif code == "birthday_month":
        qs = qs.filter(dob__month=timezone.localdate().month)
    elif code == "business":
        qs = qs.exclude(gstin="")
    return qs.distinct()
