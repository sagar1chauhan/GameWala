from django.conf import settings
from django.db import models

from core.crypto import EncryptedTextField
from core.models import SoftDeleteModel, TimeStampedModel


class Department(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class Shift(models.Model):
    name = models.CharField(max_length=60)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_minutes = models.PositiveIntegerField(default=10)
    early_out_grace_minutes = models.PositiveIntegerField(default=10)
    half_day_minutes = models.PositiveIntegerField(default=240, help_text="Worked minutes below this = absent")
    full_day_minutes = models.PositiveIntegerField(default=420, help_text="Worked minutes below this = half day")
    weekly_offs = models.JSONField(default=list, help_text="0=Mon … 6=Sun, e.g. [6]")

    def __str__(self):
        return f"{self.name} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


class Holiday(models.Model):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=100)
    is_paid = models.BooleanField(default=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.name}"


class Employee(SoftDeleteModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employee")
    employee_code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL)
    designation = models.CharField(max_length=80, blank=True)
    shift = models.ForeignKey(Shift, null=True, blank=True, on_delete=models.SET_NULL)
    joining_date = models.DateField(null=True, blank=True)
    leaving_date = models.DateField(null=True, blank=True)
    device_user_id = models.CharField(max_length=20, blank=True, db_index=True, help_text="User ID enrolled on the attendance machine")
    base_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Monthly fixed salary")
    allowances = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    bank_account = EncryptedTextField(blank=True, default="")
    ifsc = models.CharField(max_length=15, blank=True)
    pan = EncryptedTextField(blank=True, default="")
    emergency_contact = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["employee_code"]

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.employee_code})"


class LeaveType(models.Model):
    name = models.CharField(max_length=60)
    code = models.SlugField(max_length=20, unique=True)  # casual / sick / paid / unpaid
    is_paid = models.BooleanField(default=True)
    annual_quota = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class LeaveBalance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE)
    year = models.PositiveIntegerField()
    allocated = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    used = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        unique_together = ("employee", "leave_type", "year")

    @property
    def available(self):
        return self.allocated - self.used


class LeaveRequest(SoftDeleteModel):
    STATUS = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected"), ("cancelled", "Cancelled")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leaves")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    half_day = models.BooleanField(default=False)
    days = models.DecimalField(max_digits=5, decimal_places=1, default=1)
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.employee} {self.start_date}–{self.end_date}"


class SalaryAdjustment(TimeStampedModel):
    KINDS = [("incentive", "Incentive / bonus"), ("deduction", "Other deduction"), ("advance", "Advance recovery")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="adjustments")
    month = models.CharField(max_length=7, db_index=True, help_text="YYYY-MM")
    kind = models.CharField(max_length=10, choices=KINDS)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255)

    class Meta:
        ordering = ["-id"]


class PayrollRun(TimeStampedModel):
    STATUS = [("draft", "Draft"), ("review", "In review"), ("locked", "Locked / approved"), ("paid", "Paid")]
    month = models.CharField(max_length=7, unique=True, help_text="YYYY-MM")
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    rules_snapshot = models.JSONField(default=dict)
    total_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_net = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    locked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    locked_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-month"]

    def __str__(self):
        return self.month


class Payslip(models.Model):
    run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payslips")
    data = models.JSONField(default=dict, help_text="Full calculation breakdown")
    gross = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    incentives = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    paid = models.BooleanField(default=False)
    paid_reference = models.CharField(max_length=80, blank=True)

    class Meta:
        unique_together = ("run", "employee")
