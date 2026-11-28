from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils import timezone

from core.crypto import EncryptedTextField


class GWUserManager(UserManager):
    pass


class User(AbstractUser):
    """Staff and customers share one auth table. Customers have is_customer=True and no role."""

    phone = models.CharField(max_length=15, blank=True, db_index=True)
    role = models.ForeignKey("rbac.Role", null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
    manager = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reports")
    is_customer = models.BooleanField(default=False, db_index=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    failed_logins = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    must_change_password = models.BooleanField(default=False)
    totp_secret = EncryptedTextField(blank=True, default="")
    totp_enabled = models.BooleanField(default=False)
    preferred_language = models.CharField(max_length=5, default="en")
    deleted_at = models.DateTimeField(null=True, blank=True)  # soft-deactivation marker (staff)
    deleted_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    delete_reason = models.CharField(max_length=255, blank=True)

    objects = GWUserManager()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())

    # Staff soft delete keeps history (bills, repairs) intact and blocks login
    def soft_delete(self, user=None, reason=""):
        self.deleted_at = timezone.now()
        self.deleted_by = user if user and user.is_authenticated else None
        self.delete_reason = reason[:255]
        self.is_active = False
        self.save(update_fields=["deleted_at", "deleted_by", "delete_reason", "is_active"])

    def restore(self):
        self.deleted_at = None
        self.deleted_by = None
        self.delete_reason = ""
        self.is_active = True
        self.save(update_fields=["deleted_at", "deleted_by", "delete_reason", "is_active"])

    def hard_delete(self):
        return super().delete()

    def delete_blockers(self):
        return []


class OTPCode(models.Model):
    PURPOSES = [("login", "Customer login"), ("track", "Tracking"), ("checkout", "Guest checkout")]
    phone = models.CharField(max_length=15, db_index=True)
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
