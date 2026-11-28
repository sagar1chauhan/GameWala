from django.db import models

from core.models import TimeStampedModel
from core.permissions import SCOPES


class Role(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    code = models.SlugField(max_length=80, unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    description = models.CharField(max_length=255, blank=True)
    is_system = models.BooleanField(default=False)
    panel = models.CharField(max_length=30, blank=True, help_text="My Panel layout: sales/repair/support/inventory/hr/manager")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name

    def descendant_ids(self):
        ids, frontier = set(), [self.id]
        while frontier:
            kids = list(Role.objects.filter(parent_id__in=frontier).values_list("id", flat=True))
            kids = [k for k in kids if k not in ids]
            ids.update(kids)
            frontier = kids
        return ids

    def ancestors(self):
        out, node, seen = [], self.parent, set()
        while node and node.id not in seen:
            out.append(node)
            seen.add(node.id)
            node = node.parent
        return out


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    module = models.CharField(max_length=40)
    actions = models.JSONField(default=list)
    scope = models.CharField(max_length=10, choices=[(s, s) for s in SCOPES], default="all")

    class Meta:
        unique_together = ("role", "module")
