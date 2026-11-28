from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class ExchangeRequest(SoftDeleteModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        EVALUATION = "under_evaluation", "Under Evaluation"
        OFFER_SENT = "offer_sent", "Offer Sent"
        ACCEPTED = "accepted", "Accepted"
        RECEIVED = "old_device_received", "Old Device Received"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"

    ex_no = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="exchanges")
    old_invoice_item = models.ForeignKey("billing.InvoiceItem", null=True, blank=True, on_delete=models.SET_NULL)
    old_device = models.CharField(max_length=200, help_text="e.g. PS4 Slim 500GB")
    old_serial = models.CharField(max_length=80, blank=True)
    old_condition = models.CharField(max_length=200, blank=True)
    old_accessories = models.CharField(max_length=200, blank=True)
    old_purchase_year = models.CharField(max_length=10, blank=True)
    target_product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    target_description = models.CharField(max_length=200, blank=True)
    customer_expectation = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    offered_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    offer_valid_till = models.DateField(null=True, blank=True)
    evaluation_notes = models.TextField(blank=True)
    evaluated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    customer_response_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    pickup_needed = models.BooleanField(default=False)
    preowned_product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    source = models.CharField(max_length=10, default="staff")

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.ex_no} – {self.old_device}"

    def public_message_for(self, status):
        target = self.target_product.name if self.target_product_id else self.target_description
        return {
            "requested": f"We received your request to upgrade your {self.old_device} to {target}.",
            "under_evaluation": f"Your {self.old_device} is being evaluated.",
            "offer_sent": f"Exchange value offered for your {self.old_device}: ₹{self.offered_value or 0}. Please accept or reject.",
            "accepted": "You accepted the offer. Please bring / send your old device.",
            "old_device_received": "We received your old device.",
            "completed": f"Upgrade complete. Enjoy your {target}!",
            "rejected": "Sorry, we could not accept this exchange. Please contact the shop.",
        }.get(status, "")

    def notification_context(self, status, note=""):
        from django.core import signing

        link = ""
        if status == "offer_sent":
            link = f"{settings.FRONTEND_URL}/offer/exchange/{signing.dumps({'k': 'exchange', 'id': self.pk}, salt='offer')}"
        return "exchange_status", {"ref": self.ex_no, "message": self.public_message_for(status),
                                   "offer_link": link, "link": f"{settings.FRONTEND_URL}/track?ref={self.ex_no}"}
