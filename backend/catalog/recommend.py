"""Product page recommendations."""
from collections import Counter
from decimal import Decimal

from django.db.models import Q


def recommend(product, recent_ids=None, limit=8):
    from cart_orders.models import OrderItem
    from billing.models import InvoiceItem

    from .public_views import public_products

    base = public_products().exclude(pk=product.pk)

    # 1. Similar: same category (or platform), price band ±40%
    lo, hi = product.price * Decimal("0.6"), product.price * Decimal("1.4")
    similar = list(base.filter(Q(category=product.category) | Q(platform=product.platform, platform__gt=""))
                   .filter(price__gte=lo, price__lte=hi).order_by("-is_featured", "-view_count")[:limit])
    if len(similar) < 4 and product.category_id:
        similar += list(base.filter(category=product.category).exclude(pk__in=[p.pk for p in similar])[: limit - len(similar)])

    # 2. Frequently bought together – co-occurrence in orders and counter bills
    counter = Counter()
    order_ids = OrderItem.objects.filter(product=product).values_list("order_id", flat=True)[:500]
    for pid in OrderItem.objects.filter(order_id__in=list(order_ids)).exclude(product=product).values_list("product_id", flat=True):
        counter[pid] += 1
    inv_ids = InvoiceItem.objects.filter(product=product).values_list("invoice_id", flat=True)[:500]
    for pid in InvoiceItem.objects.filter(invoice_id__in=list(inv_ids)).exclude(product=product).values_list("product_id", flat=True):
        if pid:
            counter[pid] += 1
    top = [pid for pid, _ in counter.most_common(limit)]
    fbt_map = {p.pk: p for p in base.filter(pk__in=top)}
    fbt = [fbt_map[i] for i in top if i in fbt_map]
    if len(fbt) < 3:  # fallback: same brand, then same category accessories
        extra = base.filter(Q(brand=product.brand) | Q(category=product.category)).exclude(pk__in=[p.pk for p in fbt + similar])
        fbt += list(extra.order_by("price")[: 4 - len(fbt)])

    # 3. Accessories & games for this console (compatibility mapping set in admin), or consoles it works with
    accessories = list(base.filter(compatible_with=product)[:limit]) or list(base.filter(accessories=product)[:limit])
    if not accessories and product.platform:
        accessories = list(base.filter(platform=product.platform).exclude(category=product.category)[:limit])

    recent = []
    if recent_ids:
        rmap = {p.pk: p for p in base.filter(pk__in=recent_ids)}
        recent = [rmap[i] for i in recent_ids if i in rmap][:limit]
    return {"similar": similar[:limit], "bought_together": fbt[:limit], "accessories": accessories[:limit],
            "recently_viewed": recent}
