from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel


class Device(SoftDeleteModel):
    MODES = [("pull", "Pull over LAN (pyzk)"), ("bridge", "Via shop PC bridge agent"), ("adms", "ADMS push from device"),
             ("mock", "Mock simulator")]
    name = models.CharField(max_length=80)
    ip = models.CharField(max_length=60, blank=True)
    port = models.PositiveIntegerField(default=4370)
    comm_key = models.PositiveIntegerField(default=0, help_text="Device communication password (usually 0)")
    serial_number = models.CharField(max_length=60, blank=True, db_index=True, help_text="Needed for ADMS push")
    location = models.CharField(max_length=120, blank=True)
    mode = models.CharField(max_length=10, choices=MODES, default="pull")
    is_active = models.BooleanField(default=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_sync_status = models.CharField(max_length=20, blank=True)
    last_error = models.TextField(blank=True)
    last_record_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name


class RawPunch(models.Model):
    device = models.ForeignKey(Device, null=True, blank=True, on_delete=models.SET_NULL)
    device_user_id = models.CharField(max_length=20, db_index=True)
    punched_at = models.DateTimeField(db_index=True)
    punch_type = models.CharField(max_length=10, blank=True)
    source = models.CharField(max_length=10, default="pull")  # pull/bridge/adms/import/manual/mock
    employee = models.ForeignKey("hrm.Employee", null=True, blank=True, on_delete=models.SET_NULL, related_name="punches")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("device_user_id", "punched_at")
        ordering = ["-punched_at"]


class AttendanceDay(models.Model):
    STATUS = [("present", "Present"), ("absent", "Absent"), ("half_day", "Half day"), ("leave", "On leave"),
              ("holiday", "Holiday"), ("weekly_off", "Weekly off")]
    employee = models.ForeignKey("hrm.Employee", on_delete=models.CASCADE, related_name="attendance_days")
    date = models.DateField(db_index=True)
    first_in = models.DateTimeField(null=True, blank=True)
    last_out = models.DateTimeField(null=True, blank=True)
    worked_minutes = models.PositiveIntegerField(default=0)
    late_minutes = models.PositiveIntegerField(default=0)
    early_out_minutes = models.PositiveIntegerField(default=0)
    overtime_minutes = models.PositiveIntegerField(default=0)
    is_late = models.BooleanField(default=False)
    missing_punch = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=STATUS, default="absent", db_index=True)
    leave_type = models.CharField(max_length=20, blank=True)
    manual = models.BooleanField(default=False, help_text="Set by an approved correction – not overwritten by recompute")
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("employee", "date")
        ordering = ["-date"]


class AttendanceCorrection(models.Model):
    STATUS = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")]
    employee = models.ForeignKey("hrm.Employee", on_delete=models.CASCADE, related_name="corrections")
    date = models.DateField()
    in_time = models.TimeField(null=True, blank=True)
    out_time = models.TimeField(null=True, blank=True)
    requested_status = models.CharField(max_length=12, blank=True, choices=AttendanceDay.STATUS)
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class BridgeAgent(models.Model):
    name = models.CharField(max_length=80)
    key_hash = models.CharField(max_length=64, unique=True)
    key_hint = models.CharField(max_length=8, blank=True)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    last_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
