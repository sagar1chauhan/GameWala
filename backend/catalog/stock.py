from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import Product, ProductVariant, StockMovement


def adjust_stock(product_id, qty, type_, reference="", note="", user=None, variant_id=None, allow_negative=False,
                 damaged_delta=0, location_from=None, location_to=None):
    """Atomically change stock and write a StockMovement row. qty: + adds, − removes."""
    with transaction.atomic():
        p = Product.all_objects.select_for_update().get(pk=product_id)
        if variant_id:
            v = ProductVariant.objects.select_for_update().get(pk=variant_id)
            if v.stock_qty + qty < 0 and not allow_negative:
                raise ValidationError({"stock": f"Only {v.stock_qty} left of {v}."})
            v.stock_qty += qty
            v.save(update_fields=["stock_qty"])
        if p.stock_qty + qty < 0 and not allow_negative:
            raise ValidationError({"stock": f"Only {p.stock_qty} left of {p.name}."})
        p.stock_qty += qty
        p.damaged_qty = max(0, p.damaged_qty + damaged_delta)
        p.save(update_fields=["stock_qty", "damaged_qty"])
        return StockMovement.objects.create(
            product=p, variant_id=variant_id, type=type_, qty=qty, balance_after=p.stock_qty, reference=reference[:80],
            note=note[:255], created_by=user if (user and user.is_authenticated) else None,
            location_from=location_from, location_to=location_to)
