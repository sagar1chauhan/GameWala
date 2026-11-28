from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class Payment(TimeStampedModel):
    STATUS = [("created", "Created"), ("submitted", "Proof submitted"), ("paid", "Paid"), ("failed", "Failed"),
              ("rejected", "Rejected"), ("refunded", "Refunded"), ("partially_refunded", "Partially refunded")]
    order = models.ForeignKey("cart_orders.Order", on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=10)  # razorpay / upi / bank / cod
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS, default="created", db_index=True)
    mode = models.CharField(max_length=4, default="MOCK")
    razorpay_order_id = models.CharField(max_length=60, blank=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=60, blank=True, db_index=True)
    razorpay_signature = models.CharField(max_length=128, blank=True)
    utr = models.CharField(max_length=40, blank=True, db_index=True)
    proof = models.FileField(upload_to="payment_proofs/%Y/%m/", null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    verified_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    refund_reference = models.CharField(max_length=60, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-id"]


class WebhookEvent(models.Model):
    """Idempotency + audit for incoming webhooks."""

    source = models.CharField(max_length=20)
    event_id = models.CharField(max_length=100)
    event = models.CharField(max_length=60, blank=True)
    payload = models.JSONField(default=dict)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("source", "event_id")
