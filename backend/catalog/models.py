from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from core.models import SoftDeleteModel, TimeStampedModel

# Warranty length = `warranty_months` (kept as the column name for compatibility) counted in `warranty_unit`.
WARRANTY_UNITS = [("day", "Days"), ("month", "Months"), ("year", "Years")]


def warranty_label(qty, unit="month"):
    """'15 days', '1 year', '6 months' – empty when there is no warranty."""
    qty = int(qty or 0)
    if qty <= 0:
        return ""
    word = {"day": "day", "year": "year"}.get(unit or "month", "month")
    return f"{qty} {word}{'' if qty == 1 else 's'}"


def unique_slug(model, value, instance_pk=None, field="slug"):
    base = slugify(value)[:180] or "item"
    slug, n = base, 2
    mgr = getattr(model, "all_objects", model.objects)
    while mgr.filter(**{field: slug}).exclude(pk=instance_pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(SoftDeleteModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=190, unique=True, blank=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    image = models.ImageField(upload_to="categories/", null=True, blank=True)
    icon = models.CharField(max_length=40, blank=True)
    description = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0, db_index=True)
    is_active = models.BooleanField(default=True)
    show_in_menu = models.BooleanField(default=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    hsn_code = models.CharField(max_length=10, blank=True)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self.pk)
        super().save(*a, **kw)

    def descendant_ids(self):
        ids, frontier = {self.id}, [self.id]
        while frontier:
            kids = list(Category.objects.filter(parent_id__in=frontier).values_list("id", flat=True))
            kids = [k for k in kids if k not in ids]
            ids.update(kids)
            frontier = kids
        return ids

    def delete_blockers(self):
        n = self.products.count()
        return [f"{n} products are in this category"] if n else []


class Brand(SoftDeleteModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=190, unique=True, blank=True)
    logo = models.ImageField(upload_to="brands/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(Brand, self.name, self.pk)
        super().save(*a, **kw)


class Product(SoftDeleteModel):
    class Condition(models.TextChoices):
        NEW = "new", "New"
        PREOWNED = "preowned", "Pre-owned"
        REFURBISHED = "refurbished", "Refurbished"

    name = models.CharField(max_length=220)
    slug = models.SlugField(max_length=230, unique=True, blank=True)
    sku = models.CharField(max_length=60, unique=True)
    barcode = models.CharField(max_length=60, blank=True, db_index=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    platform = models.CharField(max_length=40, blank=True, db_index=True, help_text="PS5, PS4, Xbox Series, Switch…")
    condition = models.CharField(max_length=12, choices=Condition.choices, default=Condition.NEW, db_index=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, help_text="Selling price (incl. GST)")
    mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    hsn_code = models.CharField(max_length=10, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True,
                                   help_text="Empty = category rate, then default rate in Settings")
    stock_qty = models.IntegerField(default=0)
    damaged_qty = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=2)
    warranty_months = models.PositiveIntegerField("Warranty", default=0, help_text="Number of days / months / years (see warranty_unit)")
    warranty_unit = models.CharField(max_length=5, choices=WARRANTY_UNITS, default="month")
    track_serial = models.BooleanField(default=False)
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    specifications = models.JSONField(default=list, blank=True, help_text='[["Storage","1 TB"], …]')
    tags = models.CharField(max_length=255, blank=True)
    compatible_with = models.ManyToManyField("self", blank=True, symmetrical=False, related_name="accessories",
                                             help_text="Consoles this accessory / game works with")
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    is_deal = models.BooleanField(default=False)
    deal_ends_at = models.DateTimeField(null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal("1.000"))
    length_cm = models.PositiveIntegerField(default=30)
    breadth_cm = models.PositiveIntegerField(default=20)
    height_cm = models.PositiveIntegerField(default=10)
    avg_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    review_count = models.PositiveIntegerField(default=0)
    view_count = models.PositiveIntegerField(default=0)
    seo_title = models.CharField(max_length=200, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["is_active", "category"]), models.Index(fields=["price"])]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(Product, self.name, self.pk)
        super().save(*a, **kw)

    @property
    def discount_percent(self):
        if self.mrp and self.mrp > self.price:
            return int(round((self.mrp - self.price) * 100 / self.mrp))
        return 0

    @property
    def in_stock(self):
        return self.stock_qty > 0

    def effective_gst_rate(self):
        if self.gst_rate is not None:
            return self.gst_rate
        if self.category_id and self.category.gst_rate is not None:
            return self.category.gst_rate
        from site_settings.service import get_setting

        return Decimal(str(get_setting("invoice").get("default_gst_rate") or "18"))

    def effective_hsn(self):
        if self.hsn_code:
            return self.hsn_code
        if self.category_id and self.category.hsn_code:
            return self.category.hsn_code
        from site_settings.service import get_setting

        return get_setting("invoice").get("default_hsn") or ""

    def delete_blockers(self):
        if self.stock_qty > 0:
            return [f"{self.stock_qty} units still in stock"]
        return []


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/")
    thumb = models.ImageField(upload_to="products/thumbs/%Y/%m/", null=True, blank=True)
    alt = models.CharField(max_length=200, blank=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(max_length=120, help_text="e.g. Disc Edition / 1 TB / Black")
    sku = models.CharField(max_length=60, unique=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    mrp = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    stock_qty = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.product.name} – {self.name}"


class Review(TimeStampedModel):
    STATUS = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=120)
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=150, blank=True)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    verified_purchase = models.BooleanField(default=False)

    class Meta:
        ordering = ["-id"]


class Collection(SoftDeleteModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=190, unique=True, blank=True)
    description = models.TextField(blank=True)
    products = models.ManyToManyField(Product, blank=True, related_name="collections")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = unique_slug(Collection, self.name, self.pk)
        super().save(*a, **kw)


class GameTitle(TimeStampedModel):
    """Game List pages (searchable catalogue of titles per platform)."""

    platform = models.CharField(max_length=40, db_index=True)
    title = models.CharField(max_length=200, db_index=True)
    genre = models.CharField(max_length=80, blank=True)
    region = models.CharField(max_length=40, blank=True)
    price_note = models.CharField(max_length=80, blank=True)
    available = models.BooleanField(default=True)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["platform", "title"]
        unique_together = ("platform", "title")


# ------------------------------------------------------------------ inventory
class Supplier(SoftDeleteModel):
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.name


class StockLocation(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class PurchaseRecord(SoftDeleteModel):
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name="purchases")
    bill_no = models.CharField(max_length=60, blank=True)
    date = models.DateField()
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    stock_posted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"Purchase {self.bill_no or self.pk}"


class PurchaseItem(models.Model):
    purchase = models.ForeignKey(PurchaseRecord, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    qty = models.PositiveIntegerField()
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    serials = models.TextField(blank=True, help_text="One serial per line")


class StockMovement(models.Model):
    TYPES = [("in", "Stock in"), ("out", "Stock out"), ("adjust", "Adjustment"), ("transfer", "Transfer"),
             ("damaged", "Moved to damaged"), ("sale", "Sale"), ("return", "Customer return"),
             ("buyback", "Bought from customer"), ("purchase", "Purchase"), ("order", "Online order"),
             ("cancel", "Order cancelled")]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="movements")
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.SET_NULL)
    type = models.CharField(max_length=10, choices=TYPES, db_index=True)
    qty = models.IntegerField(help_text="+ adds stock, − removes")
    balance_after = models.IntegerField(default=0)
    reference = models.CharField(max_length=80, blank=True)
    note = models.CharField(max_length=255, blank=True)
    location_from = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    location_to = models.ForeignKey(StockLocation, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-id"]


class SerialNumber(models.Model):
    STATUS = [("in_stock", "In stock"), ("sold", "Sold"), ("returned", "Returned"), ("damaged", "Damaged"),
              ("in_repair", "In repair")]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="serials")
    serial = models.CharField(max_length=80, unique=True)
    status = models.CharField(max_length=10, choices=STATUS, default="in_stock", db_index=True)
    reference = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)