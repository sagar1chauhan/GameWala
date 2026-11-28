from datetime import timedelta

from django.utils import timezone

from core.taskq import task


@task
def sync_all_devices():
    from .models import Device
    from .services import sync_device

    total = 0
    for d in Device.objects.filter(is_active=True, mode__in=["pull", "mock"]):
        total += sync_device(d)
    return total


@task
def compute_recent():
    """Recompute yesterday + today (absences only become final after the day ends)."""
    from .services import compute_range

    today = timezone.localdate()
    return compute_range(today - timedelta(days=1), today)
