from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.viewsets import GWModelViewSet

from .defaults import DEFAULT_TEMPLATES
from .models import MessageLog, Notification, Template
from .service import deliver


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Template
        fields = "__all__"


class TemplateViewSet(GWModelViewSet):
    module = "notifications"
    queryset = Template.objects.all()
    serializer_class = TemplateSerializer
    search_fields = ["event", "name", "body"]
    filterset_fields = ["event", "channel", "is_active"]
    scope_fields = ()
    ordering = ["event", "channel"]

    def destroy(self, request, *args, **kwargs):
        # templates are configuration; deleting falls back to the built-in default text
        t = self.get_object()
        t.delete()
        return Response(status=204)

    @action(detail=False, methods=["get"])
    def defaults(self, request):
        return Response(DEFAULT_TEMPLATES)


class MessageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageLog
        fields = "__all__"


class MessageLogViewSet(GWModelViewSet):
    module = "notifications"
    queryset = MessageLog.objects.all()
    serializer_class = MessageLogSerializer
    search_fields = ["to", "body", "subject", "event"]
    filterset_fields = ["channel", "status", "event", "mode"]
    date_filter_field = "created_at"
    scope_fields = ()
    http_method_names = ["get", "post"]
    action_permissions = {"retry": "edit"}

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Not allowed."}, status=405)

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        m = self.get_object()
        if m.status not in ("failed", "queued"):
            return Response({"detail": "Only failed messages can be retried."}, status=400)
        m.status = "queued"
        m.save(update_fields=["status"])
        deliver.delay(m.id)
        m.refresh_from_db()
        return Response(MessageLogSerializer(m).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_notifications(request):
    qs = Notification.objects.filter(user=request.user)[:50]
    unread = Notification.objects.filter(user=request.user, read_at__isnull=True).count()
    return Response({"unread": unread, "results": [
        {"id": n.id, "title": n.title, "body": n.body, "link": n.link, "read": bool(n.read_at), "at": n.created_at}
        for n in qs]})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_read(request):
    ids = request.data.get("ids")
    qs = Notification.objects.filter(user=request.user, read_at__isnull=True)
    if ids:
        qs = qs.filter(id__in=ids)
    qs.update(read_at=timezone.now())
    return Response({"ok": True})
