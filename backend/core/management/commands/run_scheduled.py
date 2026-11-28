"""Run all periodic jobs once. Use this from Windows Task Scheduler / cron when Celery beat is not running.

    python manage.py run_scheduled                # everything
    python manage.py run_scheduled --only attendance
"""
from django.core.management.base import BaseCommand

JOBS = {
    "attendance": ("attendance.tasks", ["sync_all_devices", "compute_recent"]),
    "campaigns": ("whatsapp.tasks", ["run_due_campaigns"]),
    "followups": ("crm.tasks", ["follow_up_reminders"]),
    "carts": ("cart_orders.tasks", ["abandoned_cart_reminders"]),
    "shipments": ("shipping.tasks", ["refresh_open_shipments"]),
}


class Command(BaseCommand):
    help = "Run periodic jobs once (attendance sync, campaigns, reminders, shipment tracking)."

    def add_arguments(self, parser):
        parser.add_argument("--only", choices=list(JOBS.keys()))

    def handle(self, *args, **opts):
        import importlib

        for key, (mod, funcs) in JOBS.items():
            if opts.get("only") and opts["only"] != key:
                continue
            m = importlib.import_module(mod)
            for f in funcs:
                try:
                    res = getattr(m, f)()
                    self.stdout.write(f"{key}.{f}: {res}")
                except Exception as e:  # keep other jobs running
                    self.stderr.write(f"{key}.{f} failed: {e}")
