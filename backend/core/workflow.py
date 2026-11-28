"""Shared status workflow for repairs, returns, exchanges, sell-to-us and orders."""
from django.db import transaction
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from audit.service import audit_log

from .permissions import has_perm
from .viewsets import add_history

APPROVE_STATES = {"approved", "accepted_by_shop"}
REJECT_STATES = {"rejected"}


class WorkflowMixin:
    """Viewset mixin. Model needs `status` field with choices and optional `public_message_for(status)`."""

    notify_event = None  # e.g. "repair_status"

    def on_status_change(self, obj, old, new, data):
        """Hook for side effects (stock, credit notes, emails)."""

    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request, pk=None):
        obj = self.get_object()
        new = request.data.get("status")
        note = request.data.get("note", "")
        valid = {c[0] for c in obj._meta.get_field("status").choices}
        if new not in valid:
            raise ValidationError({"status": "Invalid status."})
        if new in APPROVE_STATES and not has_perm(request.user, self.module, "approve"):
            raise PermissionDenied("You cannot approve.")
        if new in REJECT_STATES and not has_perm(request.user, self.module, "reject"):
            raise PermissionDenied("You cannot reject.")
        if not has_perm(request.user, self.module, "edit") and new not in APPROVE_STATES | REJECT_STATES:
            raise PermissionDenied("You cannot change status.")
        old = obj.status
        if old == new:
            return Response(self.get_serializer(obj).data)
        with transaction.atomic():
            obj.status = new
            self.on_status_change(obj, old, new, request.data)
            obj.save()
            public = obj.public_message_for(new) if hasattr(obj, "public_message_for") else ""
            add_history(obj, new, request.user, note=note, public_message=public)
            audit_log(request, "status", obj, module=self.module, before={"status": old}, after={"status": new},
                      extra=note)
        if self.notify_event:
            from notifications.service import notify_customer_status

            notify_customer_status(self.notify_event, obj, new, note)
        return Response(self.get_serializer(obj).data)
