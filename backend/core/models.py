"""Shared base models: timestamps, soft delete, generic status history and attachments."""
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", editable=False,
    )

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def dead(self):
        return self.filter(deleted_at__isnull=False)

    def delete(self):  # bulk soft delete – never hard delete through the ORM by accident
        return super().update(deleted_at=timezone.now())

    def hard_delete(self):
        return super().delete()


class SoftDeleteManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class AllObjectsManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    pass


class SoftDeleteModel(TimeStampedModel):
    """Nothing is hard-deleted from the UI. `objects` hides deleted rows, `all_objects` shows everything."""

    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True, editable=False)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+", editable=False,
    )
    delete_reason = models.CharField(max_length=255, blank=True, editable=False)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True
        base_manager_name = "all_objects"

    @property
    def is_deleted(self):
        return self.deleted_at is not None

    def soft_delete(self, user=None, reason=""):
        self.deleted_at = timezone.now()
        self.deleted_by = user if (user and user.is_authenticated) else None
        self.delete_reason = (reason or "")[:255]
        self.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])

    def restore(self):
        self.deleted_at = None
        self.deleted_by = None
        self.delete_reason = ""
        self.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])

    def delete(self, using=None, keep_parents=False):  # pragma: no cover - guard
        raise RuntimeError("Use soft_delete(); permanent delete only through Trash (Super Admin).")

    def hard_delete(self):
        return super().delete()

    def delete_blockers(self):
        """Return a list of human readable dependency warnings (override in subclasses)."""
        return []


class StatusHistory(models.Model):
    """Timeline entry for any workflow object (repair, return, exchange, sell request, order)."""

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    status = models.CharField(max_length=40)
    note = models.TextField(blank=True)
    public_message = models.CharField(max_length=500, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["content_type", "object_id"])]


class Attachment(models.Model):
    """Photos / proofs attached to any record."""

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")
    file = models.FileField(upload_to="attachments/%Y/%m/")
    thumb = models.ImageField(upload_to="attachments/thumbs/%Y/%m/", null=True, blank=True)
    caption = models.CharField(max_length=200, blank=True)
    stage = models.CharField(max_length=40, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["content_type", "object_id"])]


class MediaAsset(models.Model):
    """Generic uploaded image (logos, banners in settings, CMS) – returns a URL."""

    file = models.ImageField(upload_to="assets/%Y/%m/")
    thumb = models.ImageField(upload_to="assets/thumbs/%Y/%m/", null=True, blank=True)
    kind = models.CharField(max_length=40, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


class Sequence(models.Model):
    """Simple named counters for human readable numbers (RJ-000123 …)."""

    name = models.CharField(max_length=40, unique=True)
    value = models.PositiveBigIntegerField(default=0)
