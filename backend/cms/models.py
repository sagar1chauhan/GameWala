from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel


class Banner(SoftDeleteModel):
    POSITIONS = [("hero", "Homepage hero slider"), ("offer", "Offer strip"), ("category", "Category page")]
    title = models.CharField(max_length=150)
    subtitle = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to="banners/", null=True, blank=True)
    mobile_image = models.ImageField(upload_to="banners/", null=True, blank=True)
    link = models.CharField(max_length=255, blank=True)
    button_text = models.CharField(max_length=40, blank=True)
    position = models.CharField(max_length=10, choices=POSITIONS, default="hero")
    theme = models.CharField(max_length=20, default="violet", help_text="Accent used when no image is uploaded")
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["position", "sort_order", "-id"]

    def __str__(self):
        return self.title


class HomeSection(TimeStampedModel):
    TYPES = [("hero", "Hero banners"), ("category_tiles", "Category tiles"), ("featured", "Featured products"),
             ("deals", "Deals with countdown"), ("trust", "Trust badges"), ("brands", "Brand strip"),
             ("testimonials", "Testimonials"), ("collection", "Product collection"), ("new", "New arrivals"),
             ("sell_cta", "Sell / Exchange call to action"), ("store_visit", "Visit our store")]
    type = models.CharField(max_length=20, choices=TYPES)
    title = models.CharField(max_length=150, blank=True)
    subtitle = models.CharField(max_length=255, blank=True)
    config = models.JSONField(default=dict, blank=True, help_text='e.g. {"collection": "ps5-bundles", "limit": 8}')
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]


class Page(SoftDeleteModel):
    slug = models.SlugField(max_length=100, unique=True)
    title = models.CharField(max_length=150)
    body = models.TextField(help_text="Plain text. Lines starting with '# ' become headings, '- ' bullets.")
    show_in_footer = models.BooleanField(default=True)
    seo_description = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.title


class FAQ(TimeStampedModel):
    question = models.CharField(max_length=255)
    answer = models.TextField()
    category = models.CharField(max_length=60, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]


class Testimonial(TimeStampedModel):
    name = models.CharField(max_length=120)
    text = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    location = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "-id"]


class ContactMessage(TimeStampedModel):
    STATUS = [("new", "New"), ("replied", "Replied"), ("closed", "Closed")]
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    subject = models.CharField(max_length=150, blank=True)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS, default="new", db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-id"]


class Theme(TimeStampedModel):
    """Store colour theme. Customers pick one from the header dropdown; admin adds / edits / deletes."""
    MODES = [("dark", "Dark"), ("light", "Light")]
    name = models.CharField(max_length=60)
    mode = models.CharField(max_length=5, choices=MODES, default="dark")
    bg = models.CharField("Page background", max_length=9, default="#0b0d14")
    panel = models.CharField("Card background", max_length=9, default="#141826")
    line = models.CharField("Border", max_length=9, default="#262c40")
    text = models.CharField("Text", max_length=9, default="#e8eaf3")
    muted = models.CharField("Secondary text", max_length=9, default="#9aa3bd")
    accent = models.CharField("Accent 1", max_length=9, default="#8b5cf6")
    accent2 = models.CharField("Accent 2", max_length=9, default="#22d3ee")
    is_default = models.BooleanField(default=False, help_text="Shown to customers who have not chosen a theme")
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Theme.objects.exclude(pk=self.pk).filter(is_default=True).update(is_default=False)