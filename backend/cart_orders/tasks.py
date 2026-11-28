from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from core.taskq import task


@task
def abandoned_cart_reminders():
    from catalog.models import Product
    from notifications.service import notify
    from site_settings.service import get_setting

    from .models import SavedCart

    hours = int(get_setting("store").get("abandoned_cart_hours") or 24)
    cutoff = timezone.now() - timedelta(hours=hours)
    n = 0
    for cart in SavedCart.objects.filter(updated_at__lte=cutoff, reminded_at__isnull=True).select_related("customer")[:200]:
        ids = [i.get("product") for i in cart.items or []]
        names = list(Product.objects.filter(pk__in=ids).values_list("name", flat=True)[:3])
        if names and cart.customer.email:
            notify("abandoned_cart", customer=cart.customer, channels=["email"],
                   context={"items": ", ".join(names), "link": f"{settings.FRONTEND_URL}/cart"}, marketing=True)
            n += 1
        cart.reminded_at = timezone.now()
        cart.save(update_fields=["reminded_at"])
    return n
