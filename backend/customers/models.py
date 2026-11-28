from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel


class Customer(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING = "profile_pending", "Profile Pending"
        COMPLETED = "profile_completed", "Profile Completed"

    class Type(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        BUSINESS = "business", "Business"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="customer_profile")
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True, db_index=True)
    name = models.CharField(max_length=150, blank=True, db_index=True)
    alt_phone = models.CharField(max_length=15, blank=True)
    dob = models.DateField(null=True, blank=True)
    anniversary = models.DateField(null=True, blank=True)
    address_line1 = models.CharField(max_length=255, blank=True)
    area = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    state_code = models.CharField(max_length=2, blank=True)
    pincode = models.CharField(max_length=6, blank=True)
    customer_type = models.CharField(max_length=10, choices=Type.choices, default=Type.INDIVIDUAL)
    business_name = models.CharField(max_length=200, blank=True)
    gstin = models.CharField(max_length=15, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    consent_terms = models.BooleanField(default=False)
    sms_opt_in = models.BooleanField(default=False)
    whatsapp_opt_in = models.BooleanField(default=False)
    preferred_language = models.CharField(max_length=5, default="en")
    source = models.CharField(max_length=30, default="walk_in")
    tags = models.ManyToManyField("crm.Tag", blank=True, related_name="customers")
    notes = models.TextField(blank=True)
    profile_completed_at = models.DateTimeField(null=True, blank=True)
    last_visit = models.DateTimeField(null=True, blank=True)
    merged_into = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.name or 'Customer'} ({self.phone})"

    @property
    def full_address(self):
        parts = [self.address_line1, self.area, self.city, self.state, self.pincode]
        return ", ".join(p for p in parts if p)

    def delete_blockers(self):
        out = []
        n = self.invoices.count()
        if n:
            out.append(f"{n} bills (they will stay, linked to this customer)")
        m = self.orders.count()
        if m:
            out.append(f"{m} online orders")
        r = self.repairs.count()
        if r:
            out.append(f"{r} repair jobs")
        return out


class OnboardingToken(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="onboarding_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    open_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-id"]


class CustomerNote(TimeStampedModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="customer_notes")
    text = models.TextField()

    class Meta:
        ordering = ["-id"]


class Address(TimeStampedModel):
    """Saved delivery addresses (portal / checkout)."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=40, default="Home")
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    line1 = models.CharField(max_length=255)
    area = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "-id"]


class Wishlist(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("customer", "product")
