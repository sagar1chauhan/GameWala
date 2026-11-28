from django.conf import settings
from django.db import models


class Template(models.Model):
    CHANNELS = [("sms", "SMS"), ("email", "Email"), ("whatsapp", "WhatsApp"), ("inapp", "In-app")]
    event = models.CharField(max_length=50, db_index=True)
    channel = models.CharField(max_length=10, choices=CHANNELS)
    name = models.CharField(max_length=120, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(help_text="Use {{variable}} placeholders")
    dlt_template_id = models.CharField(max_length=40, blank=True, help_text="DLT template id (SMS, India)")
    variables = models.CharField(max_length=255, blank=True,
                                 help_text="Comma separated variable order for DLT / WhatsApp templates")
    wa_template_name = models.CharField(max_length=120, blank=True, help_text="Approved Meta template name")
    wa_language = models.CharField(max_length=10, default="en", blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("event", "channel")
        ordering = ["event", "channel"]

    def __str__(self):
        return f"{self.event} / {self.channel}"


class MessageLog(models.Model):
    STATUS = [("queued", "Queued"), ("sent", "Sent"), ("delivered", "Delivered"), ("failed", "Failed"),
              ("mock", "Mock (not really sent)"), ("skipped", "Skipped")]
    channel = models.CharField(max_length=10, db_index=True)
    event = models.CharField(max_length=50, blank=True, db_index=True)
    to = models.CharField(max_length=200, db_index=True)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)  # variables / template info for retry
    status = models.CharField(max_length=10, choices=STATUS, default="queued", db_index=True)
    mode = models.CharField(max_length=4, default="MOCK")
    provider = models.CharField(max_length=30, blank=True)
    provider_ref = models.CharField(max_length=120, blank=True)
    error = models.TextField(blank=True)
    attempts = models.PositiveIntegerField(default=0)
    related = models.CharField(max_length=60, blank=True, help_text="e.g. repairs.RepairJob:12")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class Notification(models.Model):
    """In-app notification bell."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=255, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
