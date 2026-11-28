from django.db import models

from core.crypto import EncryptedJSONField


class Setting(models.Model):
    """One row per settings section (business, invoice, bank, store, notifications, hr, …)."""

    key = models.CharField(max_length=50, unique=True)
    value = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.key


class IntegrationConfig(models.Model):
    MODES = [("MOCK", "Mock / Sandbox"), ("LIVE", "Live")]
    name = models.CharField(max_length=30, unique=True)  # sms, email, razorpay, shiprocket, whatsapp, attendance
    mode = models.CharField(max_length=4, choices=MODES, blank=True, help_text="Empty = use value from .env")
    provider = models.CharField(max_length=40, blank=True)
    config = models.JSONField(default=dict, blank=True)  # non secret
    secrets = EncryptedJSONField(blank=True, default=dict)  # encrypted at rest
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
