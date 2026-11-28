"""Demo data for local testing. Every created row id is recorded so `remove_demo` can delete it before go-live.

    python manage.py seed_demo            # create
    python manage.py remove_demo          # delete everything created here
"""
import io
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

DEMO_PASSWORD = "GameWala@2026"

ROLE_USERS = [
    ("superadmin", "Santosh", "Rathor", "super_admin", "Owner"),
    ("admin", "Aakash", "Verma", "admin", "Admin"),
    ("storemanager", "Rohit", "Jain", "store_manager", "Store Manager"),
    ("salesmanager", "Neha", "Sharma", "sales_manager", "Sales Manager"),
    ("inventorymanager", "Vikas", "Patel", "inventory_manager", "Inventory Manager"),
    ("repairmanager", "Imran", "Khan", "repair_manager", "Repair Manager"),
    ("hrmanager", "Pooja", "Mishra", "hr_manager", "HR / Accounts"),
    ("sales1", "Amit", "Yadav", "sales_staff", "Sales Executive"),
    ("sales2", "Karan", "Soni", "sales_staff", "Sales Executive"),
    ("tech1", "Sameer", "Qureshi", "repair_technician", "Technician"),
    ("tech2", "Deepak", "Chouhan", "repair_technician", "Technician"),
    ("support1", "Riya", "Gupta", "customer_support", "Support Executive"),
    ("inventory1", "Manish", "Rathore", "inventory_staff", "Store Keeper"),
]

CATEGORY_TREE = {
    "PlayStation": ["PS5", "PS4", "PS3", "PS2", "PSP"],
    "Xbox": ["Xbox Series", "Xbox One S / One X", "Xbox 360"],
    "Nintendo": ["Nintendo Switch", "Nintendo Switch Games"],
    "Gaming Consoles": [],
    "Games": ["PS5 Games", "PS4 Games", "Xbox Games"],
    "Accessories": ["PlayStation Accessories", "Xbox Accessories", "Headsets", "Controllers"],
    "Gaming PCs": [],
    "PC / Laptop": [],
    "Retro Gaming": ["8-bit", "16-bit Sega"],
    "Television Gaming": [],
    "Pre-owned": [],
}

# name, category, brand, platform, condition, price, mrp, stock, warranty, gst, specs
PRODUCTS = [
    ("PlayStation 5 Slim Disc Edition 1TB", "PS5", "Sony", "PS5", "new", 49990, 54990, 6, 12, 18, [["Storage", "1 TB SSD"], ["Resolution", "Up to 4K 120Hz"], ["In the box", "Console, DualSense, HDMI cable"]]),
    ("PlayStation 5 Slim Digital Edition", "PS5", "Sony", "PS5", "new", 42990, 44990, 4, 12, 18, [["Storage", "1 TB SSD"], ["Disc drive", "No"]]),
    ("PlayStation 5 Pro 2TB", "PS5", "Sony", "PS5", "new", 74990, 79990, 2, 12, 18, [["Storage", "2 TB SSD"], ["GPU", "Upgraded with PSSR"]]),
    ("PlayStation 4 Slim 1TB (Pre-owned)", "PS4", "Sony", "PS4", "preowned", 19990, 27990, 5, 6, 18, [["Storage", "1 TB HDD"], ["Condition", "Tested, 9/10"]]),
    ("PlayStation 4 Pro 1TB (Refurbished)", "PS4", "Sony", "PS4", "refurbished", 24990, 34990, 3, 6, 18, [["Resolution", "4K checkerboard"]]),
    ("PlayStation 3 Super Slim 500GB (Pre-owned)", "PS3", "Sony", "PS3", "preowned", 8990, 12990, 4, 3, 18, [["Storage", "500 GB"]]),
    ("PlayStation 2 Slim with 2 Controllers (Pre-owned)", "PS2", "Sony", "PS2", "preowned", 4990, 6990, 6, 3, 18, [["Includes", "2 controllers, 8MB card"]]),
    ("PSP 3000 Handheld (Pre-owned)", "PSP", "Sony", "PSP", "preowned", 6490, 8990, 3, 3, 18, [["Screen", "4.3 inch"]]),
    ("Xbox Series X 1TB", "Xbox Series", "Microsoft", "Xbox Series", "new", 54990, 59990, 3, 12, 18, [["Storage", "1 TB SSD"], ["Resolution", "4K 120Hz"]]),
    ("Xbox Series S 512GB", "Xbox Series", "Microsoft", "Xbox Series", "new", 34990, 37990, 5, 12, 18, [["Storage", "512 GB SSD"]]),
    ("Xbox One S 1TB (Pre-owned)", "Xbox One S / One X", "Microsoft", "Xbox One", "preowned", 16990, 22990, 3, 6, 18, [["Storage", "1 TB"]]),
    ("Xbox 360 Slim 250GB (Pre-owned)", "Xbox 360", "Microsoft", "Xbox 360", "preowned", 7990, 10990, 2, 3, 18, []),
    ("Nintendo Switch OLED", "Nintendo Switch", "Nintendo", "Switch", "new", 32990, 34990, 4, 12, 18, [["Screen", "7 inch OLED"]]),
    ("Nintendo Switch Lite", "Nintendo Switch", "Nintendo", "Switch", "new", 19990, 21990, 4, 12, 18, []),
    ("The Legend of Zelda: Tears of the Kingdom (Switch)", "Nintendo Switch Games", "Nintendo", "Switch", "new", 4999, 5499, 8, 0, 18, []),
    ("Mario Kart 8 Deluxe (Switch)", "Nintendo Switch Games", "Nintendo", "Switch", "new", 4499, 4999, 9, 0, 18, []),
    ("EA Sports FC 25 (PS5)", "PS5 Games", "EA", "PS5", "new", 3999, 4999, 15, 0, 18, []),
    ("Marvel's Spider-Man 2 (PS5)", "PS5 Games", "Sony", "PS5", "new", 4499, 4999, 10, 0, 18, []),
    ("God of War Ragnarok (PS5)", "PS5 Games", "Sony", "PS5", "new", 3999, 4499, 7, 0, 18, []),
    ("GTA V Premium Edition (PS4)", "PS4 Games", "Rockstar", "PS4", "new", 1999, 2499, 12, 0, 18, []),
    ("The Last of Us Part II (PS4, Pre-owned)", "PS4 Games", "Sony", "PS4", "preowned", 999, 1999, 6, 0, 18, []),
    ("Forza Horizon 5 (Xbox)", "Xbox Games", "Microsoft", "Xbox Series", "new", 3499, 3999, 6, 0, 18, []),
    ("DualSense Wireless Controller – White", "PlayStation Accessories", "Sony", "PS5", "new", 5490, 6390, 20, 12, 18, [["Battery", "Rechargeable"]]),
    ("DualSense Edge Pro Controller", "PlayStation Accessories", "Sony", "PS5", "new", 18990, 19990, 3, 12, 18, []),
    ("DualShock 4 Controller (Pre-owned)", "PlayStation Accessories", "Sony", "PS4", "preowned", 2490, 4490, 8, 3, 18, []),
    ("PS5 DualSense Charging Station", "PlayStation Accessories", "Sony", "PS5", "new", 2690, 2990, 10, 6, 18, []),
    ("PlayStation Portal Remote Player", "PlayStation Accessories", "Sony", "PS5", "new", 18990, 19990, 2, 12, 18, []),
    ("Xbox Wireless Controller – Carbon Black", "Xbox Accessories", "Microsoft", "Xbox Series", "new", 5190, 5590, 12, 12, 18, []),
    ("Pulse 3D Wireless Headset", "Headsets", "Sony", "PS5", "new", 8490, 9990, 6, 12, 18, []),
    ("HyperX Cloud II Gaming Headset", "Headsets", "HyperX", "PC", "new", 6990, 8990, 7, 24, 18, []),
    ("8BitDo Ultimate Bluetooth Controller", "Controllers", "8BitDo", "Switch", "new", 4490, 4990, 6, 12, 18, []),
    ("Nintendo Switch Pro Controller", "Controllers", "Nintendo", "Switch", "new", 5990, 6490, 5, 12, 18, []),
    ("GameWala Ryzen 5 RTX 4060 Gaming PC", "Gaming PCs", "GameWala", "PC", "new", 79990, 89990, 2, 24, 18, [["CPU", "Ryzen 5 7600"], ["GPU", "RTX 4060 8GB"], ["RAM", "16 GB DDR5"]]),
    ("GameWala Intel i7 RTX 4070 Super Gaming PC", "Gaming PCs", "GameWala", "PC", "new", 139990, 154990, 1, 24, 18, []),
    ("ASUS TUF Gaming A15 Laptop", "PC / Laptop", "ASUS", "PC", "new", 74990, 89990, 2, 12, 18, []),
    ("8-bit TV Video Game with 400 Games", "8-bit", "Retro", "Retro", "new", 1490, 1990, 15, 3, 18, []),
    ("Sega Genesis 16-bit Mini Console", "16-bit Sega", "Sega", "Retro", "new", 4490, 5490, 4, 6, 18, []),
    ("Retro HDMI Stick 10,000 Games", "Television Gaming", "Retro", "Retro", "new", 2490, 3490, 10, 3, 18, []),
    ("Sony 55\" Bravia 4K Gaming TV", "Television Gaming", "Sony", "TV", "new", 64990, 79990, 1, 24, 28, []),
    ("PS5 Console Cover Plate – Midnight Black", "PlayStation Accessories", "Sony", "PS5", "new", 4490, 4990, 5, 0, 18, []),
]

PLATFORM_COLORS = {"PS5": ("#1e3a8a", "#60a5fa"), "PS4": ("#0f172a", "#3b82f6"), "PS3": ("#111827", "#9ca3af"), "PS2": ("#1f2937", "#a78bfa"),
                   "PSP": ("#18181b", "#f472b6"), "Xbox Series": ("#052e16", "#22c55e"), "Xbox One": ("#14532d", "#4ade80"),
                   "Xbox 360": ("#1a2e05", "#a3e635"), "Switch": ("#7f1d1d", "#f87171"), "PC": ("#2e1065", "#a855f7"),
                   "Retro": ("#78350f", "#fbbf24"), "TV": ("#0c4a6e", "#38bdf8")}


def art(title, platform, size=(800, 800)):
    """Simple generated product artwork (replace with real photos from Admin)."""
    from PIL import Image, ImageDraw, ImageFont

    c1, c2 = PLATFORM_COLORS.get(platform, ("#1f2937", "#8b5cf6"))
    img = Image.new("RGB", size, c1)
    d = ImageDraw.Draw(img)
    w, h = size
    r1, g1, b1 = (int(c1[i:i + 2], 16) for i in (1, 3, 5))
    r2, g2, b2 = (int(c2[i:i + 2], 16) for i in (1, 3, 5))
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(r1 + (r2 - r1) * t * 0.6), int(g1 + (g2 - g1) * t * 0.6), int(b1 + (b2 - b1) * t * 0.6)))
    d.ellipse([w * 0.55, -h * 0.15, w * 1.25, h * 0.55], outline=c2, width=6)
    d.rounded_rectangle([w * 0.18, h * 0.32, w * 0.82, h * 0.62], radius=40, fill=(10, 12, 20), outline=c2, width=5)

    def font(sz):
        for path in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(path, sz)
            except OSError:
                continue
        return ImageFont.load_default()

    import os

    here = os.path.join(os.path.dirname(__file__), "..", "..", "fonts", "DejaVuSans-Bold.ttf")
    try:
        big = ImageFont.truetype(here, int(h * 0.09))
        small = ImageFont.truetype(here, int(h * 0.04))
    except OSError:
        big, small = font(int(h * 0.09)), font(int(h * 0.04))
    d.text((w * 0.5, h * 0.47), platform.upper(), fill=c2, font=big, anchor="mm")
    words, lines, cur = title.split(), [], ""
    for wd in words:
        if len(cur + " " + wd) > 26:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    for i, ln in enumerate(lines[:3]):
        d.text((w * 0.5, h * 0.74 + i * h * 0.055), ln, fill=(240, 240, 250), font=small, anchor="mm")
    d.text((w * 0.06, h * 0.06), "GAMEWALA", fill=(255, 255, 255), font=small)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=82)
    return ContentFile(buf.getvalue(), name=f"{platform.lower().replace(' ', '-')}-{random.randint(1000, 9999)}.webp")


class Command(BaseCommand):
    help = "Create demo data (removable with remove_demo)."

    def handle(self, *args, **opts):
        from site_settings.models import Setting

        if Setting.objects.filter(key="demo_seed").exists():
            self.stdout.write(self.style.WARNING("Demo data already exists. Run remove_demo first to re-seed."))
            return
        call_command("setup_gamewala")
        self.created = {}
        random.seed(42)
        with transaction.atomic():
            self.users()
            self.catalog()
            self.cms()
            self.customers()
            self.crm()
        # billing etc. outside the big transaction so numbering works like production
        self.billing()
        self.orders()
        self.service_flows()
        self.hr()
        self.whatsapp()
        Setting.objects.update_or_create(key="demo_seed", defaults={"value": self.created})
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Staff password for every demo user: {DEMO_PASSWORD}"))
        for u, *_ in ROLE_USERS:
            self.stdout.write(f"  {u}")

    def track(self, obj):
        self.created.setdefault(obj._meta.label, []).append(obj.pk)
        return obj

    # ------------------------------------------------------------------
    def users(self):
        from accounts.models import User
        from hrm.models import Department, Employee, Shift
        from rbac.models import Role

        roles = {r.code: r for r in Role.objects.all()}
        depts = {n: self.track(Department.objects.get_or_create(name=n)[0]) for n in ("Management", "Sales", "Service", "Inventory", "HR & Accounts")}
        shift = Shift.objects.first()
        dept_for = {"super_admin": "Management", "admin": "Management", "store_manager": "Management", "sales_manager": "Sales",
                    "sales_staff": "Sales", "customer_support": "Sales", "repair_manager": "Service", "repair_technician": "Service",
                    "inventory_manager": "Inventory", "inventory_staff": "Inventory", "hr_manager": "HR & Accounts"}
        salary = {"super_admin": 0, "admin": 45000, "store_manager": 35000, "sales_manager": 28000, "inventory_manager": 25000,
                  "repair_manager": 30000, "hr_manager": 26000, "sales_staff": 15000, "repair_technician": 18000,
                  "customer_support": 14000, "inventory_staff": 13000}
        self.staff = {}
        for i, (uname, fn, ln, role, desig) in enumerate(ROLE_USERS, start=1):
            u = User.objects.filter(username=uname).first()
            if not u:
                u = User(username=uname, first_name=fn, last_name=ln, email=f"{uname}@gamewala.local",
                         phone=f"98{random.randint(10000000, 99999999)}", role=roles[role], is_staff=role == "super_admin",
                         is_superuser=role == "super_admin")
                u.set_password(DEMO_PASSWORD)
                u.save()
                self.track(u)
            self.staff[uname] = u
            if role != "super_admin" and not hasattr(u, "employee"):
                self.track(Employee.objects.create(
                    user=u, employee_code=f"GW{i:03d}", department=depts[dept_for[role]], designation=desig, shift=shift,
                    joining_date=date(2024, 4, 1) + timedelta(days=30 * i), device_user_id=str(100 + i),
                    base_salary=salary[role], allowances=Decimal(salary[role]) * Decimal("0.1")))
        st = self.staff
        for uname, mgr in (("sales1", "salesmanager"), ("sales2", "salesmanager"), ("support1", "salesmanager"),
                           ("tech1", "repairmanager"), ("tech2", "repairmanager"), ("inventory1", "inventorymanager"),
                           ("salesmanager", "storemanager"), ("repairmanager", "storemanager"), ("inventorymanager", "storemanager"),
                           ("hrmanager", "storemanager"), ("storemanager", "admin")):
            st[uname].manager = st[mgr]
            st[uname].save(update_fields=["manager"])

    def catalog(self):
        from catalog.models import Brand, Category, GameTitle, Product, ProductImage
        from catalog.stock import adjust_stock

        cats = {}
        for i, (parent, kids) in enumerate(CATEGORY_TREE.items()):
            p = self.track(Category.objects.create(name=parent, sort_order=i, seo_title=f"{parent} – Buy online in Indore | GameWala"))
            cats[parent] = p
            for j, k in enumerate(kids):
                cats[k] = self.track(Category.objects.create(name=k, parent=p, sort_order=j))
        cats["Games"].gst_rate = Decimal("18")
        cats["Games"].hsn_code = "950450"
        cats["Games"].save()
        brands = {}
        self.products = []
        for row in PRODUCTS:
            name, cat, brand, platform, cond, price, mrp, stock, warranty, gst, specs = row
            if brand not in brands:
                brands[brand] = self.track(Brand.objects.create(name=brand))
            p = self.track(Product.objects.create(
                name=name, sku=f"GW-{len(self.products) + 1:04d}", category=cats[cat], brand=brands[brand], platform=platform,
                condition=cond, price=price, mrp=mrp, hsn_code="9504" if "Games" not in cat else "950450", gst_rate=gst,
                warranty_months=warranty, track_serial=warranty >= 6 and "Games" not in cat, specifications=specs,
                short_description=f"{'Brand new' if cond == 'new' else 'Quality tested ' + cond.replace('preowned', 'pre-owned')} {name.split('(')[0].strip()} from GameWala, Indore.",
                description=f"{name}.\n\nBuy at GameWala, MG Road, Indore or order online with delivery across India. "
                            f"{'Includes ' + str(warranty) + ' months warranty. ' if warranty else ''}Every device is tested before dispatch.",
                is_featured=price > 30000 or "DualSense" in name, is_deal=random.random() < 0.25,
                deal_ends_at=timezone.now() + timedelta(days=5), low_stock_threshold=2,
                tags=f"{platform}, {cat}, {brand}"))
            img = ProductImage(product=p, alt=name)
            img.image.save(f"p{p.pk}.webp", art(name, platform), save=False)
            img.save()
            adjust_stock(p.id, stock, "in", "Opening stock (demo)")
            self.products.append(p)
        by_platform = {}
        for p in self.products:
            by_platform.setdefault(p.platform, []).append(p)
        for p in self.products:  # accessories / games compatible with consoles of same platform
            if p.category.parent and p.category.parent.name in ("Accessories", "Games") or p.category.name.endswith("Games"):
                consoles = [c for c in by_platform.get(p.platform, []) if c.category.parent and c.category.parent.name in ("PlayStation", "Xbox", "Nintendo")]
                p.compatible_with.set(consoles)
        titles = {"PS2": ["God of War", "GTA San Andreas", "Tekken 5", "Need for Speed Most Wanted", "Shadow of the Colossus", "Black"],
                  "PS3": ["The Last of Us", "Uncharted 2", "Red Dead Redemption", "Gran Turismo 6", "Metal Gear Solid 4"],
                  "PS4": ["God of War", "Spider-Man", "Ghost of Tsushima", "Horizon Zero Dawn", "Bloodborne", "Days Gone", "FIFA 23"],
                  "PS5": ["Spider-Man 2", "Demon's Souls", "Ratchet & Clank: Rift Apart", "Returnal", "Astro Bot", "Gran Turismo 7"],
                  "Switch": ["Zelda: Breath of the Wild", "Super Mario Odyssey", "Animal Crossing", "Pokemon Scarlet", "Smash Bros Ultimate"]}
        for plat, ts in titles.items():
            for t in ts:
                self.track(GameTitle.objects.create(platform=plat, title=t, genre=random.choice(["Action", "Adventure", "Racing", "Sports", "RPG"]),
                                                    available=random.random() > 0.15, price_note=random.choice(["", "Pre-owned available", "New & used"])))

    def cms(self):
        from cart_orders.models import Coupon
        from cms.models import Banner, Testimonial

        for i, (title, sub, plat, link) in enumerate([
            ("PS5 Slim is here", "Disc & Digital in stock · No-cost EMI · 1 year warranty", "PS5", "/category/ps5"),
            ("Upgrade PS4 → PS5", "Exchange your old console and pay only the difference", "PS4", "/exchange"),
            ("Expert console repair", "HDMI port, overheating, disc drive – track your repair online", "PC", "/repair"),
        ]):
            b = Banner(title=title, subtitle=sub, link=link, button_text="Explore", sort_order=i, position="hero")
            b.image.save(f"banner{i}.webp", art(title, plat, (1600, 640)), save=False)
            b.save()
            self.track(b)
        self.track(Banner.objects.create(title="Weekend deal: extra ₹500 off on controllers", subtitle="Use code PAD500",
                                         link="/category/controllers", position="offer"))
        for code, t, v, mn in (("WELCOME10", "percent", 10, 999), ("PAD500", "flat", 500, 4000), ("FREESHIP", "free_shipping", 0, 0)):
            self.track(Coupon.objects.create(code=code, type=t, value=v, min_order=mn, max_discount=2000 if t == "percent" else None,
                                             description=f"Demo coupon {code}", ends_at=timezone.now() + timedelta(days=60), usage_limit=500))
        for n, txt, loc in (("Arjun M.", "Got my PS4 HDMI port fixed in 2 days. Tracking page was super helpful.", "Vijay Nagar"),
                            ("Sneha P.", "Exchanged my old PS4 for a PS5 Slim – fair price and quick billing.", "Palasia"),
                            ("Faizan K.", "Genuine games at good prices, delivered to Bhopal in 3 days.", "Bhopal")):
            self.track(Testimonial.objects.create(name=n, text=txt, location=loc, rating=5))

    def customers(self):
        from customers.models import Customer

        names = ["Rahul Sharma", "Priya Verma", "Ankit Jain", "Sana Shaikh", "Vivek Patidar", "Megha Agrawal", "Harsh Malviya",
                 "Ritika Joshi", "Aditya Tiwari", "Nikhil Dubey", "Kavya Rao", "Tanmay Bansal"]
        areas = ["Vijay Nagar", "Palasia", "Rajwada", "Bhawarkua", "Sapna Sangeeta", "Annapurna", "Rau", "Nipania"]
        self.customers_ = []
        for i, n in enumerate(names):
            c = self.track(Customer.objects.create(
                phone=f"9{random.randint(100000000, 999999999)}", name=n, email=f"{n.split()[0].lower()}{i}@example.com",
                address_line1=f"{random.randint(10, 300)}, {random.choice(['Scheme 54', 'Sector B', 'Main Road', 'Ward 12'])}",
                area=random.choice(areas), city="Indore" if i != 5 else "Mumbai", state="Madhya Pradesh" if i != 5 else "Maharashtra",
                state_code="23" if i != 5 else "27", pincode="452010" if i != 5 else "400001", status="profile_completed",
                consent_terms=True, sms_opt_in=True, whatsapp_opt_in=i % 3 != 0, profile_completed_at=timezone.now(),
                created_by=self.staff["sales1"], dob=date(1995 + i % 10, (i % 12) + 1, 10 + i)))
            self.customers_.append(c)
        biz = self.customers_[3]
        biz.customer_type, biz.business_name, biz.gstin = "business", "Shaikh Gaming Zone", "23AAACS1234A1Z" + "X"
        from core.india import gstin_checksum_char

        biz.gstin = "23AAACS1234A1Z" + gstin_checksum_char("23AAACS1234A1Z")
        biz.save()
        for i in range(3):
            self.track(Customer.objects.create(phone=f"8{random.randint(100000000, 999999999)}", email=f"walkin{i}@example.com",
                                               status="profile_pending", created_by=self.staff["sales2"]))

    def crm(self):
        from crm.models import FollowUp, Lead, Tag

        tags = [self.track(Tag.objects.create(name=n, color=c)) for n, c in (("VIP", "amber"), ("PS5 buyer", "blue"), ("Repair", "red"))]
        self.customers_[0].tags.add(tags[0], tags[1])
        for i, (n, interest, stage, src) in enumerate((("Yash", "PS5 Pro on EMI", "interested", "whatsapp"), ("Monika", "Gaming PC under 80k", "negotiation", "website"),
                                                       ("Irfan", "Sell PS4 Pro", "new", "call"), ("Gaurav", "Switch OLED", "contacted", "walk_in"),
                                                       ("Tina", "Xbox Series S gift", "won", "instagram"))):
            lead = self.track(Lead.objects.create(name=n, phone=f"7{random.randint(100000000, 999999999)}", interest=interest, stage=stage,
                                                  source=src, owner=self.staff["sales1" if i % 2 else "sales2"], expected_value=random.randint(5, 80) * 1000))
            self.track(FollowUp.objects.create(title=f"Call {n} about {interest}", lead=lead, due_at=timezone.now() + timedelta(days=i - 1),
                                               assigned_to=lead.owner))

    def billing(self):
        from billing.services import finalize, save_draft

        self.invoices = []
        for i in range(14):
            c = self.customers_[i % len(self.customers_)]
            prods = random.sample(self.products[:32], k=random.randint(1, 3))
            kind = "gst" if i % 4 else "non_gst"
            items = []
            for p in prods:
                it = {"product": p.id, "qty": 1}
                if p.track_serial:
                    it["serial"] = f"SN{p.pk:03d}{i:03d}{random.randint(100, 999)}"
                items.append(it)
            data = {"kind": kind, "customer": c.id, "items": items, "date": timezone.localdate() - timedelta(days=random.randint(0, 50))}
            if i == 3:
                data["customer_gstin"] = c.gstin
            seller = self.staff["sales1" if i % 2 else "sales2"]
            inv = save_draft(data, seller)
            paid = inv.total if i % 5 else inv.total - Decimal("2000")
            pays = [{"mode": random.choice(["cash", "upi", "card"]), "amount": paid}] if i % 3 else \
                [{"mode": "cash", "amount": Decimal(paid) / 2}, {"mode": "upi", "amount": paid - Decimal(paid) / 2}]
            finalize(inv, seller, pays)
            self.track(inv)
            self.invoices.append(inv)

    def orders(self):
        from cart_orders.services import mark_paid, place_order

        for i, (pm, paid) in enumerate((("cod", False), ("razorpay", True), ("upi", False))):
            c = self.customers_[i + 4]
            o = place_order(c, None, {"name": c.name, "phone": c.phone, "email": c.email, "line1": c.address_line1, "area": c.area,
                                      "city": c.city, "state": c.state, "pincode": c.pincode},
                            [{"product": self.products[16 + i].id, "qty": 1}, {"product": self.products[22].id, "qty": 1}], pm)
            if paid:
                mark_paid(o, note="Demo payment")
            self.track(o)

    def service_flows(self):
        from core.viewsets import add_history
        from repairs.models import RepairJob
        from returns_mgmt.models import ReturnRequest
        from upgrades.models import ExchangeRequest
        from buyback.models import SellRequest
        from core.numbering import next_code

        statuses = [s for s, _ in RepairJob.Status.choices if s not in ("rejected", "cancelled")]
        problems = ["HDMI port not working", "Overheating and shutting down", "Disc not reading", "Controller drift",
                    "No power", "Fan noise", "Blue light of death", "Wi-Fi not connecting"]
        for i, st in enumerate(statuses):
            c = self.customers_[i % len(self.customers_)]
            tech = self.staff["tech1" if i % 2 else "tech2"]
            days = random.randint(2, 6)
            job = RepairJob.objects.create(
                job_no=next_code("RJ", 6), customer=c, product_name=random.choice(["PS4 Slim", "PS5 Disc", "Xbox One S", "Switch OLED", "PS4 Pro"]),
                serial=f"RS{random.randint(100000, 999999)}", problem=problems[i % len(problems)], accessories="Power cable",
                received_by=self.staff["repairmanager" if i % 3 else "sales1"], assigned_to=tech if st not in ("requested", "received") else None,
                status=st, estimated_charges=random.randint(8, 45) * 100, estimated_days=days,
                expected_completion_date=timezone.localdate() + timedelta(days=days - i % 3),
                estimate_status="approved" if statuses.index(st) > 3 else ("sent" if st == "estimate_sent" else "not_sent"),
                completed_at=timezone.now() if statuses.index(st) >= statuses.index("repair_completed") else None,
                final_charges=random.randint(8, 45) * 100 if statuses.index(st) >= statuses.index("repair_completed") else None,
                created_by=self.staff["repairmanager"])
            for s in statuses[: statuses.index(st) + 1]:
                add_history(job, s, job.received_by, public_message=job.public_message_for(s))
            self.track(job)
        inv = self.invoices[1]
        item = inv.items.first()
        for st in ("requested", "approved", "inspection"):
            r = ReturnRequest.objects.create(rma_no=next_code("RT", 6), customer=inv.customer, invoice=inv, invoice_item=item,
                                             product=item.product, product_name=item.description, purchase_date=inv.date,
                                             amount=item.total, reason="defective", description="Stopped working after a week",
                                             status=st, received_by=self.staff["support1"], created_by=self.staff["support1"])
            add_history(r, st, None, public_message=r.public_message_for(st))
            self.track(r)
        ex = ExchangeRequest.objects.create(ex_no=next_code("EX", 6), customer=self.customers_[2], old_device="PS4 Slim 500GB",
                                            old_condition="Good, minor scratches", target_product=self.products[0], offered_value=15000,
                                            status="offer_sent", evaluated_by=self.staff["storemanager"], source="portal")
        add_history(ex, "requested", None, public_message=ex.public_message_for("requested"))
        add_history(ex, "offer_sent", None, public_message=ex.public_message_for("offer_sent"))
        self.track(ex)
        for st in ("submitted", "offer_sent"):
            s = SellRequest.objects.create(sr_no=next_code("SL", 6), customer=self.customers_[6], item_name="Xbox One X 1TB",
                                           brand="Microsoft", condition="good", expected_price=18000,
                                           offer_price=15500 if st == "offer_sent" else None, status=st, source="website")
            add_history(s, st, None, public_message=s.public_message_for(st))
            self.track(s)

    def hr(self):
        from attendance.models import Device, RawPunch
        from attendance.services import compute_range, store_punches
        from hrm.models import Employee, Holiday, LeaveRequest, LeaveType, SalaryAdjustment
        from hrm.services import decide_leave, generate_run

        dev = self.track(Device.objects.create(name="Shop entrance (mock)", ip="mock", mode="mock", location="Counter"))
        today = timezone.localdate()
        start = (today.replace(day=1) - timedelta(days=1)).replace(day=1) - timedelta(days=1)
        start = start.replace(day=1)  # two months back
        self.track(Holiday.objects.get_or_create(date=start + timedelta(days=14), defaults={"name": "Local festival"})[0])
        rows = []
        for emp in Employee.objects.select_related("shift"):
            rnd = random.Random(emp.pk)
            d = start
            while d <= today:
                offs = emp.shift.weekly_offs if emp.shift_id else [1]
                if d.weekday() not in offs and rnd.random() > 0.07:
                    inn = datetime.combine(d, emp.shift.start_time) + timedelta(minutes=rnd.randint(-15, 40))
                    rows.append((emp.device_user_id, timezone.make_aware(inn), "0"))
                    if d < today:
                        out = datetime.combine(d, emp.shift.end_time) + timedelta(minutes=rnd.randint(-60, 45))
                        if rnd.random() > 0.04:  # sometimes a missing out-punch
                            rows.append((emp.device_user_id, timezone.make_aware(out), "1"))
                d += timedelta(days=1)
        store_punches(rows, dev, "mock")
        self.created.setdefault("attendance.RawPunch", []).extend(list(RawPunch.objects.filter(device=dev).values_list("id", flat=True)))
        compute_range(start, today)
        casual, unpaid = LeaveType.objects.get(code="casual"), LeaveType.objects.get(code="unpaid")
        for i, uname in enumerate(("sales1", "tech1", "support1", "inventory1")):
            emp = self.staff[uname].employee
            d0 = start + timedelta(days=20 + i * 3)
            lr = LeaveRequest.objects.create(employee=emp, leave_type=casual if i % 2 else unpaid, start_date=d0, end_date=d0,
                                             days=1, reason="Family function", created_by=self.staff[uname])
            if i < 3:
                decide_leave(lr, i != 2, self.staff["hrmanager"], "OK" if i != 2 else "Busy week, please choose another date")
            self.track(lr)
        prev_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        self.track(SalaryAdjustment.objects.create(employee=self.staff["sales1"].employee, month=prev_month, kind="incentive",
                                                   amount=2500, reason="Sales target achieved (PS5 x 6)"))
        self.track(SalaryAdjustment.objects.create(employee=self.staff["tech1"].employee, month=prev_month, kind="advance",
                                                   amount=1000, reason="Advance taken 05th"))
        run = generate_run(prev_month, self.staff["hrmanager"])
        self.track(run)

    def whatsapp(self):
        from whatsapp.models import Campaign, QuickReply, WATemplate
        from whatsapp.service import build_recipients, run_campaign_batch

        t = self.track(WATemplate.objects.create(name="festive_offer", category="MARKETING", status="approved",
                                                 body="Hi {{1}}, festive offer at GameWala! Up to 20% off on PS5 accessories. Visit MG Road or shop online.",
                                                 example_values=["Rahul"], variable_mapping=["name"]))
        self.track(WATemplate.objects.create(name="repair_update", category="UTILITY", status="approved",
                                             body="Hi {{1}}, update on repair {{2}}: {{3}}", example_values=["Rahul", "RJ-000001", "Ready for pickup"]))
        c = self.track(Campaign.objects.create(name="Diwali accessories offer", template=t, segment="opted_in", status="scheduled",
                                               throttle_per_minute=50))
        build_recipients(c)
        run_campaign_batch(c)
        for title, text in (("Shop timing", "We are open 11 AM to 9 PM, Monday to Saturday."), ("Location", "Shop No. 1, Opp. Novelty Market, MG Road, Indore.")):
            self.track(QuickReply.objects.create(title=title, text=text))


__all__ = ["time"]
