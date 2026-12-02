from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class Coupon(SoftDeleteModel):
    TYPES = [("percent", "Percentage"), ("flat", "Flat amount"), ("free_shipping", "Free shipping"), ("bogo", "Buy one get one")]
    code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=200, blank=True)
    type = models.CharField(max_length=15, choices=TYPES, default="percent")
    value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    min_order = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    per_customer_limit = models.PositiveIntegerField(default=1)
    used_count = models.PositiveIntegerField(default=0)
    categories = models.ManyToManyField("catalog.Category", blank=True, help_text="Empty = all products")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class Order(SoftDeleteModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Pending payment"
        PLACED = "placed", "Placed"
        CONFIRMED = "confirmed", "Confirmed"
        PACKED = "packed", "Packed"
        SHIPPED = "shipped", "Shipped"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"
        READY_PICKUP = "ready_for_pickup", "Ready for pickup"
        CANCELLED = "cancelled", "Cancelled"
        RETURNED = "returned", "Returned"

    PAYMENT_METHODS = [("razorpay", "Razorpay"), ("upi", "UPI (manual)"), ("bank", "Bank transfer"), ("cod", "Cash on delivery")]
    PAYMENT_STATUS = [("pending", "Pending"), ("submitted", "Proof submitted"), ("paid", "Paid"), ("failed", "Failed"),
                      ("refunded", "Refunded"), ("cod", "Collect on delivery")]

    number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending", db_index=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15, db_index=True)
    email = models.EmailField(blank=True)
    line1 = models.CharField(max_length=255)
    area = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)
    gstin = models.CharField(max_length=15, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cod_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    coupon_code = models.CharField(max_length=30, blank=True)
    notes = models.TextField(blank=True)
    delivery_mode = models.CharField(max_length=10, default="ship", choices=[("ship", "Ship"), ("pickup", "Store pickup")])
    stock_released = models.BooleanField(default=False)
    cancel_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.number

    def public_message_for(self, status):
        return {
            "placed": "Your order is placed.", "confirmed": "Your order is confirmed and being prepared.",
            "packed": "Your order is packed.", "shipped": "Your order is shipped.",
            "out_for_delivery": "Your order is out for delivery.", "delivered": "Your order has been delivered.",
            "ready_for_pickup": "Your order is ready. Please collect from the shop.",
            "cancelled": "Your order was cancelled.", "returned": "Your order was returned.",
        }.get(status, "")

    def notification_context(self, status, note=""):
        ev = {"shipped": "order_shipped", "delivered": "order_delivered"}.get(status)
        if not ev:
            return None
        sh = self.shipments_qs().first()
        return ev, {"order_no": self.number, "courier": sh.courier if sh else "", "awb": sh.awb if sh else "",
                    "link": f"{settings.FRONTEND_URL}/track?ref={self.number}"}

    def shipments_qs(self):
        from django.contrib.contenttypes.models import ContentType

        from shipping.models import Shipment

        return Shipment.objects.filter(content_type=ContentType.objects.get_for_model(Order), object_id=self.pk).order_by("-id")


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, on_delete=models.SET_NULL)
    variant = models.ForeignKey("catalog.ProductVariant", null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=60, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    qty = models.PositiveIntegerField()
    total = models.DecimalField(max_digits=12, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    hsn_code = models.CharField(max_length=10, blank=True)
    warranty_months = models.PositiveIntegerField(default=0)
    warranty_unit = models.CharField(max_length=5, default="month")


class SavedCart(models.Model):
    """Server copy of a logged-in customer's cart – used for abandoned cart reminders."""

    customer = models.OneToOneField("customers.Customer", on_delete=models.CASCADE, related_name="saved_cart")
    items = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)
    reminded_at = models.DateTimeField(null=True, blank=True)