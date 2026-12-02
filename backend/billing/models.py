from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel


class TaxRate(models.Model):
    name = models.CharField(max_length=60)
    rate = models.DecimalField(max_digits=5, decimal_places=2)
    hsn_code = models.CharField(max_length=10, blank=True)
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["rate"]

    def __str__(self):
        return f"{self.name} ({self.rate}%)"


class InvoiceSeries(models.Model):
    kind = models.CharField(max_length=10)  # gst / non_gst / credit
    fy = models.CharField(max_length=5)     # 26-27
    prefix = models.CharField(max_length=10)
    next_number = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("kind", "fy")


class Invoice(SoftDeleteModel):
    class Kind(models.TextChoices):
        GST = "gst", "GST Bill"
        NON_GST = "non_gst", "Non-GST Bill"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        FINAL = "final", "Final"
        CANCELLED = "cancelled", "Cancelled"

    number = models.CharField(max_length=30, blank=True, db_index=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.GST)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    date = models.DateField(db_index=True)
    fy = models.CharField(max_length=5, blank=True)
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    customer_name = models.CharField(max_length=200, blank=True)
    customer_phone = models.CharField(max_length=15, blank=True, db_index=True)
    customer_email = models.EmailField(blank=True)
    customer_address = models.TextField(blank=True)
    customer_state = models.CharField(max_length=80, blank=True)
    customer_state_code = models.CharField(max_length=2, blank=True)
    customer_gstin = models.CharField(max_length=15, blank=True)
    business_name = models.CharField(max_length=200, blank=True)
    place_of_supply = models.CharField(max_length=2, blank=True)
    is_interstate = models.BooleanField(default=False)
    prices_include_tax = models.BooleanField(default=True)
    order = models.ForeignKey("cart_orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    exchange = models.ForeignKey("upgrades.ExchangeRequest", null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    repair = models.ForeignKey("repairs.RepairJob", null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    taxable_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    igst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    exchange_adjustment = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    balance_due = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=10, default="unpaid", db_index=True)  # unpaid/partial/paid
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)
    salesperson = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    finalized_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["kind", "date"])]

    def __str__(self):
        return self.number or f"Draft #{self.pk}"

    def delete_blockers(self):
        if self.status == "final":
            return ["Final invoices should be cancelled (credit note), not deleted"]
        return []


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL)
    description = models.CharField(max_length=255)
    hsn_code = models.CharField(max_length=10, blank=True)
    serial = models.CharField(max_length=80, blank=True)
    warranty_months = models.PositiveIntegerField(default=0)
    warranty_unit = models.CharField(max_length=5, default="month")
    qty = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount_type = models.CharField(max_length=8, default="amount")  # amount / percent
    discount_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    taxable = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    igst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    returned_qty = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return self.description


class InvoicePayment(TimeStampedModel):
    MODES = [("cash", "Cash"), ("upi", "UPI"), ("card", "Card"), ("bank", "Bank transfer"), ("cheque", "Cheque"),
             ("online", "Online (Razorpay)"), ("adjust", "Adjustment")]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    mode = models.CharField(max_length=10, choices=MODES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reference = models.CharField(max_length=80, blank=True)
    date = models.DateField()

    class Meta:
        ordering = ["date", "id"]


class CreditNote(TimeStampedModel):
    number = models.CharField(max_length=30, unique=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="credit_notes")
    date = models.DateField()
    reason = models.CharField(max_length=255)
    items = models.JSONField(default=list)  # [{item_id, description, qty, taxable, cgst, sgst, igst, total}]
    taxable = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sgst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    igst = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    refund_mode = models.CharField(max_length=20, blank=True)
    refund_reference = models.CharField(max_length=80, blank=True)
    restocked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.number


class WarrantyRecord(models.Model):
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="warranties")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL)
    invoice_item = models.ForeignKey(InvoiceItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="warranties")
    product_name = models.CharField(max_length=255)
    serial = models.CharField(max_length=80, blank=True, db_index=True)
    start_date = models.DateField()
    end_date = models.DateField(db_index=True)
    void = models.BooleanField(default=False)

    class Meta:
        ordering = ["-end_date"]