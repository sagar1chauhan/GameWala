from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel


class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)
    color = models.CharField(max_length=20, default="violet")

    def __str__(self):
        return self.name


class Lead(SoftDeleteModel):
    SOURCES = [("walk_in", "Walk-in"), ("website", "Website"), ("whatsapp", "WhatsApp"), ("call", "Call"),
               ("instagram", "Instagram"), ("referral", "Referral"), ("other", "Other")]
    STAGES = [("new", "New"), ("contacted", "Contacted"), ("interested", "Interested"), ("negotiation", "Negotiation"),
              ("won", "Won"), ("lost", "Lost")]
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15, db_index=True)
    email = models.EmailField(blank=True)
    source = models.CharField(max_length=20, choices=SOURCES, default="walk_in")
    stage = models.CharField(max_length=20, choices=STAGES, default="new", db_index=True)
    interest = models.CharField(max_length=200, blank=True, help_text="e.g. PS5 Slim, repair, sell PS4")
    expected_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="leads")
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="leads")
    tags = models.ManyToManyField(Tag, blank=True)
    notes = models.TextField(blank=True)
    lost_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.name} – {self.interest or self.phone}"


class FollowUp(TimeStampedModel):
    STATUS = [("open", "Open"), ("done", "Done"), ("cancelled", "Cancelled")]
    title = models.CharField(max_length=200)
    lead = models.ForeignKey(Lead, null=True, blank=True, on_delete=models.CASCADE, related_name="follow_ups")
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.CASCADE, related_name="follow_ups")
    due_at = models.DateTimeField(db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="follow_ups")
    note = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="open", db_index=True)
    done_at = models.DateTimeField(null=True, blank=True)
    reminded = models.BooleanField(default=False)

    class Meta:
        ordering = ["due_at"]


class LeadActivity(models.Model):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=20, default="note")  # note/call/whatsapp/visit/stage
    text = models.TextField()
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
