from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Pull punches from attendance devices (LAN, pyzk) and recompute days. --simulate creates mock punches."

    def add_arguments(self, parser):
        parser.add_argument("--device", type=int)
        parser.add_argument("--simulate", action="store_true", help="Generate mock punches for mapped staff (today)")
        parser.add_argument("--days", type=int, default=1)

    def handle(self, *args, **opts):
        from attendance.models import Device
        from attendance.services import simulate_punches, sync_device

        qs = Device.objects.filter(is_active=True)
        if opts.get("device"):
            qs = qs.filter(pk=opts["device"])
        for d in qs:
            n = simulate_punches(d, opts["days"]) if opts["simulate"] else sync_device(d)
            self.stdout.write(f"{d.name}: {n} new punches ({d.last_sync_status or 'ok'})")
