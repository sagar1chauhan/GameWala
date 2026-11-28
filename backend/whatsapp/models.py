from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel


class WATemplate(TimeStampedModel):
    CATEGORIES = [("MARKETING", "Marketing"), ("UTILITY", "Utility"), ("AUTHENTICATION", "Authentication")]
    STATUS = [("draft", "Draft"), ("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("paused", "Paused")]
    name = models.SlugField(max_length=120, help_text="lowercase_with_underscores (Meta rule)")
    language = models.CharField(max_length=10, default="en")
    category = models.CharField(max_length=20, choices=CATEGORIES, default="MARKETING")
    header_text = models.CharField(max_length=60, blank=True)
    body = models.TextField(help_text="Use {{1}}, {{2}} for variables")
    footer = models.CharField(max_length=60, blank=True)
    buttons = models.JSONField(default=list, blank=True, help_text='[{"type":"URL","text":"Shop","url":"https://…"}]')
    example_values = models.JSONField(default=list, blank=True, help_text='Sample values for {{1}}, {{2}} …')
    variable_mapping = models.JSONField(default=list, blank=True, help_text='Customer fields for each variable, e.g. ["name"]')
    status = models.CharField(max_length=10, choices=STATUS, default="draft", db_index=True)
    meta_id = models.CharField(max_length=60, blank=True)
    rejection_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("name", "language")
        ordering = ["-id"]

    def __str__(self):
        return f"{self.name} ({self.language})"


class Campaign(SoftDeleteModel):
    STATUS = [("draft", "Draft"), ("scheduled", "Scheduled"), ("running", "Running"), ("completed", "Completed"),
              ("cancelled", "Cancelled")]
    name = models.CharField(max_length=150)
    template = models.ForeignKey(WATemplate, on_delete=models.PROTECT)
    segment = models.CharField(max_length=30, default="opted_in")
    segment_params = models.JSONField(default=dict, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    throttle_per_minute = models.PositiveIntegerField(default=30)
    status = models.CharField(max_length=10, choices=STATUS, default="draft", db_index=True)
    total = models.PositiveIntegerField(default=0)
    sent = models.PositiveIntegerField(default=0)
    delivered = models.PositiveIntegerField(default=0)
    read = models.PositiveIntegerField(default=0)
    failed = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.name


class CampaignRecipient(models.Model):
    STATUS = [("queued", "Queued"), ("sent", "Sent"), ("delivered", "Delivered"), ("read", "Read"), ("failed", "Failed"),
              ("skipped", "Skipped (opted out)")]
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="recipients")
    customer = models.ForeignKey("customers.Customer", null=True, on_delete=models.SET_NULL)
    phone = models.CharField(max_length=15)
    variables = models.JSONField(default=list)
    status = models.CharField(max_length=10, choices=STATUS, default="queued", db_index=True)
    wa_message_id = models.CharField(max_length=120, blank=True, db_index=True)
    error = models.CharField(max_length=255, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("campaign", "phone")


class Conversation(models.Model):
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="wa_conversations")
    phone = models.CharField(max_length=15, unique=True)
    name = models.CharField(max_length=150, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    last_inbound_at = models.DateTimeField(null=True, blank=True)
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_message = models.CharField(max_length=255, blank=True)
    unread = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, default="open", choices=[("open", "Open"), ("closed", "Closed")])

    class Meta:
        ordering = ["-last_message_at"]


class WAMessage(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    direction = models.CharField(max_length=3, choices=[("in", "Incoming"), ("out", "Outgoing")])
    type = models.CharField(max_length=12, default="text")  # text / template / image / document / note
    body = models.TextField(blank=True)
    media_url = models.CharField(max_length=500, blank=True)
    wa_message_id = models.CharField(max_length=120, blank=True, db_index=True)
    status = models.CharField(max_length=12, default="sent")  # queued/sent/delivered/read/failed/received
    error = models.CharField(max_length=255, blank=True)
    is_internal_note = models.BooleanField(default=False)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class QuickReply(models.Model):
    title = models.CharField(max_length=60)
    text = models.TextField()

    def __str__(self):
        return self.title
