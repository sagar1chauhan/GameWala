"""Idempotent production setup: roles + permission matrix, default settings, tax rates, leave types, CMS defaults.
Safe to run many times. Does NOT create demo data."""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create default roles, settings, tax rates, leave types and website pages (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--owner-username", help="Create a Super Admin user with this username")
        parser.add_argument("--owner-password", help="Password for the Super Admin user")
        parser.add_argument("--owner-email", default="")

    def handle(self, *args, **opts):
        from accounts.models import User
        from billing.models import TaxRate
        from cms.models import FAQ, HomeSection, Page
        from hrm.models import LeaveType, Shift
        from rbac.defaults import ensure_default_roles
        from site_settings.defaults import DEFAULTS
        from site_settings.models import Setting

        roles = ensure_default_roles()
        for key in DEFAULTS:
            Setting.objects.get_or_create(key=key, defaults={"value": {}})
        for name, rate in (("Exempt / Nil", 0), ("GST 5%", 5), ("GST 12%", 12), ("GST 18%", 18), ("GST 28%", 28)):
            TaxRate.objects.get_or_create(name=name, defaults={"rate": rate})
        for code, name, paid, quota in (("casual", "Casual leave", True, 6), ("sick", "Sick leave", True, 6),
                                        ("paid", "Paid / earned leave", True, 12), ("unpaid", "Unpaid leave", False, 0)):
            LeaveType.objects.get_or_create(code=code, defaults={"name": name, "is_paid": paid, "annual_quota": quota})
        from datetime import time

        Shift.objects.get_or_create(name="Shop shift", defaults={"start_time": time(10, 30), "end_time": time(20, 30),
                                                                  "grace_minutes": 15, "weekly_offs": [1]})
        if not HomeSection.objects.exists():
            for i, (t, title) in enumerate([("hero", ""), ("category_tiles", "Shop by category"), ("deals", "Deals of the week"),
                                            ("featured", "Featured consoles & games"), ("trust", ""), ("new", "New arrivals"),
                                            ("sell_cta", "Sell or upgrade your console"), ("brands", "Top brands"),
                                            ("testimonials", "What gamers say")]):
                HomeSection.objects.create(type=t, title=title, sort_order=i)
        pages = {
            "about-us": ("About GameWala", "# Indore's gaming destination\nGameWala on MG Road, Indore sells new and pre-owned consoles, games and accessories, and repairs PlayStation, Xbox and Nintendo devices.\n\nEdit this page from Admin → Website → Pages."),
            "return-policy": ("Return & refund policy", "# Returns\nPlease replace this text with your return policy (Admin → Website → Pages)."),
            "warranty-policy": ("Warranty policy", "# Warranty\nPlease replace this text with your warranty terms."),
            "privacy-policy": ("Privacy policy", "# Privacy\nPlease replace this text with your privacy policy."),
            "terms": ("Terms & conditions", "# Terms\nPlease replace this text with your terms and conditions."),
            "shipping-policy": ("Shipping policy", "# Shipping\nPlease replace this text with your shipping policy."),
        }
        for slug, (title, body) in pages.items():
            Page.objects.get_or_create(slug=slug, defaults={"title": title, "body": body})
        if not FAQ.objects.exists():
            FAQ.objects.create(question="Do you repair PS4 / PS5 consoles?", answer="Yes. Drop it at the shop or book a pickup from the Repair page. You can track the repair online.")
            FAQ.objects.create(question="Can I sell my old console?", answer="Yes. Use 'Sell to us', add photos and your expected price. We send an offer you can accept online.")
        if opts.get("owner_username") and opts.get("owner_password"):
            u, created = User.objects.get_or_create(username=opts["owner_username"], defaults={"email": opts["owner_email"]})
            u.set_password(opts["owner_password"])
            u.is_staff = u.is_superuser = True
            u.is_customer = False
            u.role = roles["super_admin"]
            u.save()
            self.stdout.write(self.style.SUCCESS(f"Super Admin '{u.username}' {'created' if created else 'updated'}."))
        self.stdout.write(self.style.SUCCESS("GameWala defaults are ready."))
