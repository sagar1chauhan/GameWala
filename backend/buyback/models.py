from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class SellRequest(SoftDeleteModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        REVIEW = "under_review", "Under Review"
        OFFER_SENT = "offer_sent", "Offer Sent"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        RECEIVED = "item_received", "Item Received"
        PAID = "paid", "Paid"
        COMPLETED = "completed", "Completed"

    sr_no = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="sell_requests")
    item_name = models.CharField(max_length=200)
    category = models.ForeignKey("catalog.Category", null=True, blank=True, on_delete=models.SET_NULL)
    brand = models.CharField(max_length=80, blank=True)
    model = models.CharField(max_length=120, blank=True)
    serial = models.CharField(max_length=80, blank=True)
    condition = models.CharField(max_length=20, default="good",
                                 choices=[("like_new", "Like new"), ("good", "Good"), ("fair", "Fair"), ("faulty", "Faulty")])
    accessories = models.CharField(max_length=200, blank=True)
    has_bill = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    expected_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    offer_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    review_notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    customer_response_at = models.DateTimeField(null=True, blank=True)
    pickup_needed = models.BooleanField(default=False)
    payout_method = models.CharField(max_length=10, blank=True, choices=[("cash", "Cash"), ("upi", "UPI"), ("bank", "Bank"), ("credit", "Store credit")])
    payout_details = models.CharField(max_length=200, blank=True)
    payout_reference = models.CharField(max_length=80, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    inventory_product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    source = models.CharField(max_length=10, default="website")

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.sr_no} – {self.item_name}"

    def public_message_for(self, status):
        return {
            "submitted": f"We received your request to sell your {self.item_name}.",
            "under_review": "Our team is reviewing your item.",
            "offer_sent": f"Our offer for your {self.item_name}: ₹{self.offer_price or 0}. Please accept or reject.",
            "accepted": "Offer accepted. Please bring / send the item to the shop.",
            "rejected": "Sorry, we cannot buy this item right now.",
            "item_received": "We received your item and are checking it.",
            "paid": f"Payment of ₹{self.offer_price or 0} has been made to you.",
            "completed": "Thank you for selling to GameWala!",
        }.get(status, "")

    def notification_context(self, status, note=""):
        from django.core import signing

        link = ""
        if status == "offer_sent":
            link = f"{settings.FRONTEND_URL}/offer/sell/{signing.dumps({'k': 'sell', 'id': self.pk}, salt='offer')}"
        return "buyback_status", {"ref": self.sr_no, "message": self.public_message_for(status),
                                  "offer_link": link, "link": f"{settings.FRONTEND_URL}/track?ref={self.sr_no}"}
