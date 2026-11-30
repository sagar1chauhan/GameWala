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
        from cms.models import FAQ, HomeSection, Page, Theme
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
        if not HomeSection.objects.filter(type="store_visit").exists():
            # Added in Nov 2026. To hide it, switch "Active" off in Admin → Website (do not delete; setup re-adds it).
            HomeSection.objects.create(type="store_visit", title="Visit the GameWala store", sort_order=99)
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
        if not Theme.objects.exists():
            for i, (name, mode, c) in enumerate([
                ("GameWala Dark", "dark", ["#0b0d14", "#141826", "#262c40", "#e8eaf3", "#9aa3bd", "#8b5cf6", "#22d3ee"]),
                ("Light", "light", ["#f4f5fa", "#ffffff", "#e3e6ef", "#151826", "#5b637a", "#7c3aed", "#0891b2"]),
                ("PlayStation Blue", "dark", ["#050b1a", "#0c1730", "#1c2c52", "#e6edff", "#93a4c8", "#2563eb", "#38bdf8"]),
                ("Xbox Green", "dark", ["#060d08", "#0e1a12", "#1d3324", "#e7f5ea", "#94b59c", "#16a34a", "#a3e635"]),
                ("Nintendo Red", "dark", ["#120707", "#1f0d0d", "#3a1a1a", "#fdeaea", "#c49a9a", "#e11d48", "#f97316"]),
            ]):
                Theme.objects.create(name=name, mode=mode, sort_order=i, is_default=(i == 0),
                                     **dict(zip(["bg", "panel", "line", "text", "muted", "accent", "accent2"], c)))
        if opts.get("owner_username") and opts.get("owner_password"):
            u, created = User.objects.get_or_create(username=opts["owner_username"], defaults={"email": opts["owner_email"]})
            u.set_password(opts["owner_password"])
            u.is_staff = u.is_superuser = True
            u.is_customer = False
            u.role = roles["super_admin"]
            u.save()
            self.stdout.write(self.style.SUCCESS(f"Super Admin '{u.username}' {'created' if created else 'updated'}."))
        self.stdout.write(self.style.SUCCESS("GameWala defaults are ready."))