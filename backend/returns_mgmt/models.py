from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class ReturnRequest(SoftDeleteModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PICKUP_SCHEDULED = "pickup_scheduled", "Pickup Scheduled"
        RECEIVED = "product_received", "Product Received"
        INSPECTION = "inspection", "Inspection"
        REFUND_PROCESSING = "refund_processing", "Refund Processing"
        COMPLETED = "completed", "Completed"

    REASONS = [("defective", "Defective / not working"), ("wrong_item", "Wrong item received"),
               ("damaged", "Damaged in transit"), ("not_as_described", "Not as described"),
               ("changed_mind", "Changed mind"), ("other", "Other")]
    REFUND_METHODS = [("original", "Original payment method"), ("upi", "UPI"), ("bank", "Bank transfer"),
                      ("cash", "Cash at shop"), ("store_credit", "Store credit"), ("replacement", "Replacement")]

    rma_no = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="returns")
    invoice = models.ForeignKey("billing.Invoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="returns")
    invoice_item = models.ForeignKey("billing.InvoiceItem", null=True, blank=True, on_delete=models.SET_NULL)
    order = models.ForeignKey("cart_orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="returns")
    order_item = models.ForeignKey("cart_orders.OrderItem", null=True, blank=True, on_delete=models.SET_NULL)
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=255)
    sku = models.CharField(max_length=60, blank=True)
    serial = models.CharField(max_length=80, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    qty = models.PositiveIntegerField(default=1)
    reason = models.CharField(max_length=20, choices=REASONS)
    description = models.TextField(blank=True)
    condition = models.CharField(max_length=120, blank=True)
    refund_method = models.CharField(max_length=15, choices=REFUND_METHODS, default="original")
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    refund_reference = models.CharField(max_length=80, blank=True)
    upi_or_bank_details = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    restock_action = models.CharField(max_length=10, default="restock",
                                      choices=[("restock", "Back to stock"), ("damaged", "Damaged stock"), ("none", "No stock change")])
    inspection_notes = models.TextField(blank=True)
    credit_note = models.ForeignKey("billing.CreditNote", null=True, blank=True, on_delete=models.SET_NULL)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    source = models.CharField(max_length=10, default="staff")  # staff / portal

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.rma_no} – {self.product_name}"

    def public_message_for(self, status):
        return {
            "requested": "We received your return request and will review it shortly.",
            "approved": "Your return is approved.",
            "rejected": "Sorry, your return request was not approved. Please contact the shop for details.",
            "pickup_scheduled": "Pickup of the product is scheduled.",
            "product_received": "We received the product.",
            "inspection": "The product is being inspected.",
            "refund_processing": f"Your refund of ₹{self.refund_amount or self.amount} is being processed.",
            "completed": "Your return is complete.",
        }.get(status, "")

    def notification_context(self, status, note=""):
        msg = self.public_message_for(status) + (f" Note: {note}" if note else "")
        return "return_status", {"ref": self.rma_no, "message": msg, "link": f"{settings.FRONTEND_URL}/track?ref={self.rma_no}"}
