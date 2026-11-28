from core.taskq import task


@task
def refresh_open_shipments():
    from .models import Shipment
    from .services import refresh

    n = 0
    for sh in Shipment.objects.exclude(status__in=["delivered", "cancelled", "rto", "draft", "awaiting_confirmation", "failed"]).exclude(awb="")[:200]:
        refresh(sh)
        n += 1
    return n
