from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from core.models import TimeStampedModel


class Shipment(TimeStampedModel):
    STATUS = [("draft", "Draft"), ("awaiting_confirmation", "Awaiting confirmation"), ("confirmed", "Confirmed"),
              ("booked", "Booked"), ("pickup_scheduled", "Pickup scheduled"), ("picked_up", "Picked up"),
              ("in_transit", "In transit"), ("out_for_delivery", "Out for delivery"), ("delivered", "Delivered"),
              ("cancelled", "Cancelled"), ("rto", "Returned to origin"), ("failed", "Booking failed")]
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    ref = models.CharField(max_length=30, db_index=True, help_text="Order / repair / return number")
    direction = models.CharField(max_length=8, default="forward", choices=[("forward", "Forward"), ("reverse", "Reverse pickup")])
    status = models.CharField(max_length=25, choices=STATUS, default="draft", db_index=True)
    admin_confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    admin_confirmed_at = models.DateTimeField(null=True, blank=True)
    client_confirmed = models.BooleanField(default=False)
    client_confirmed_at = models.DateTimeField(null=True, blank=True)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, default=1)
    length_cm = models.PositiveIntegerField(default=30)
    breadth_cm = models.PositiveIntegerField(default=20)
    height_cm = models.PositiveIntegerField(default=10)
    declared_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cod_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    items = models.JSONField(default=list)
    mode = models.CharField(max_length=4, default="MOCK")
    courier = models.CharField(max_length=80, blank=True)
    courier_id = models.CharField(max_length=20, blank=True)
    rate = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    sr_order_id = models.CharField(max_length=40, blank=True)
    sr_shipment_id = models.CharField(max_length=40, blank=True, db_index=True)
    awb = models.CharField(max_length=40, blank=True, db_index=True)
    label_url = models.URLField(blank=True)
    manifest_url = models.URLField(blank=True)
    tracking_url = models.URLField(blank=True)
    pickup_date = models.DateField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["content_type", "object_id"])]

    def __str__(self):
        return f"{self.ref} {self.awb or self.status}"


class ShipmentEvent(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=40)
    description = models.CharField(max_length=255, blank=True)
    location = models.CharField(max_length=120, blank=True)
    at = models.DateTimeField()
    raw = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["at", "id"]
