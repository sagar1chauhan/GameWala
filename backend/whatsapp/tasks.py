from core.taskq import task


@task
def run_due_campaigns():
    from .models import Campaign
    from .service import run_campaign_batch

    total = 0
    for c in Campaign.objects.filter(status__in=["scheduled", "running"]):
        total += run_campaign_batch(c)
    return total
