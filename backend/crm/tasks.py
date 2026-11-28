from django.utils import timezone

from core.taskq import task


@task
def follow_up_reminders():
    from notifications.service import notify_user

    from .models import FollowUp

    due = FollowUp.objects.filter(status="open", reminded=False, due_at__lte=timezone.now()).select_related("assigned_to")
    n = 0
    for f in due[:200]:
        if f.assigned_to:
            notify_user(f.assigned_to, f"Follow-up due: {f.title}", f.note[:200], link="/admin/crm/follow-ups")
        f.reminded = True
        f.save(update_fields=["reminded"])
        n += 1
    return n
