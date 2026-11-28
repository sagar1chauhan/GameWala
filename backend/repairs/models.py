from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class RepairJob(SoftDeleteModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested (online)"
        RECEIVED = "received", "Received"
        INSPECTION = "inspection_pending", "Inspection Pending"
        ESTIMATE_SENT = "estimate_sent", "Estimate Sent"
        ESTIMATE_APPROVED = "estimate_approved", "Estimate Approved"
        IN_REPAIR = "in_repair", "In Repair"
        WAITING_PARTS = "waiting_parts", "Waiting for Parts"
        COMPLETED = "repair_completed", "Repair Completed"
        QC = "quality_check", "Quality Check"
        READY_DELIVERY = "ready_for_delivery", "Ready for Delivery"
        READY_PICKUP = "ready_for_pickup", "Ready for Pickup"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for Delivery"
        DELIVERED = "delivered", "Delivered"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    job_no = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="repairs")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=200)
    brand = models.CharField(max_length=80, blank=True)
    model = models.CharField(max_length=120, blank=True)
    serial = models.CharField(max_length=80, blank=True, db_index=True)
    purchase_date = models.DateField(null=True, blank=True)
    invoice = models.ForeignKey("billing.Invoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_jobs")
    warranty_status = models.CharField(max_length=12, default="unknown",
                                       choices=[("in_warranty", "In warranty"), ("expired", "Warranty expired"),
                                                ("unknown", "No shop warranty found")])
    warranty_until = models.DateField(null=True, blank=True)
    problem = models.CharField(max_length=255)
    complaint = models.TextField(blank=True)
    accessories = models.CharField(max_length=255, blank=True)
    condition_notes = models.TextField(blank=True)
    intake_mode = models.CharField(max_length=10, default="drop", choices=[("drop", "Drop at shop"), ("pickup", "Shiprocket pickup")])
    delivery_mode = models.CharField(max_length=10, default="pickup", choices=[("pickup", "Customer collects"), ("ship", "Ship back")])
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="repairs_received")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="repairs_assigned")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    priority = models.CharField(max_length=10, default="normal", choices=[("low", "Low"), ("normal", "Normal"), ("high", "High")])
    inspection_notes = models.TextField(blank=True)
    parts_needed = models.TextField(blank=True)
    estimated_charges = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    estimated_days = models.PositiveIntegerField(null=True, blank=True)
    expected_completion_date = models.DateField(null=True, blank=True)
    estimate_status = models.CharField(max_length=10, default="not_sent",
                                       choices=[("not_sent", "Not sent"), ("sent", "Sent"), ("approved", "Approved"), ("rejected", "Rejected")])
    final_charges = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    internal_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.job_no} – {self.product_name}"

    def public_message_for(self, status):
        d = self.expected_completion_date.strftime("%d %b") if self.expected_completion_date else ""
        eta = f" Expected in {self.estimated_days} days (by {d})." if self.estimated_days and d else ""
        return {
            "requested": "We received your repair request. Our team will contact you.",
            "received": f"Your {self.product_name} has been received at our shop.",
            "inspection_pending": f"Your {self.product_name} is waiting for inspection.",
            "estimate_sent": f"Inspection done. Estimated charges ₹{self.estimated_charges or 0}.{eta} Please approve.",
            "estimate_approved": f"Thanks for approving. Repair will start soon.{eta}",
            "in_repair": f"Your {self.product_name} is under repair.{eta}",
            "waiting_parts": f"We are waiting for parts for your {self.product_name}.{eta}",
            "repair_completed": f"Repair of your {self.product_name} is complete.",
            "quality_check": "Your device is in final quality check.",
            "ready_for_delivery": "Your device is ready and will be shipped soon.",
            "ready_for_pickup": "Your device is ready. Please collect it from the shop.",
            "out_for_delivery": "Your device is out for delivery.",
            "delivered": "Your device has been delivered. Thank you!",
            "rejected": "Your repair request could not be accepted. Please contact the shop.",
            "cancelled": "Your repair job was cancelled.",
        }.get(status, "")

    def notification_context(self, status, note=""):
        from site_settings.service import get_setting

        ctx = {"job_no": self.job_no, "product": self.product_name, "message": self.public_message_for(status),
               "link": f"{settings.FRONTEND_URL}/track?ref={self.job_no}", "amount": self.final_charges or self.estimated_charges or 0,
               "days": self.estimated_days or "", "expected_date": self.expected_completion_date or ""}
        if status in ("ready_for_pickup", "ready_for_delivery"):
            b = get_setting("business")
            ctx["completed_date"] = (self.completed_at.strftime("%d %b %Y") if self.completed_at else "")
            ctx["delivery_instructions"] = (
                f"Please collect it from {b.get('shop_name')}, {b.get('address_line1')}, {b.get('address_line2')} "
                f"({b.get('business_hours')})." if status == "ready_for_pickup"
                else "It will be shipped to your address; you will get the tracking number by SMS.")
            return "repair_completed", ctx
        if status == "estimate_sent":
            return None  # estimate has its own message with approval link
        return "repair_status", ctx
