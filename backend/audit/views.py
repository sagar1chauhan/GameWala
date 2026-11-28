from rest_framework import serializers

from core.viewsets import GWModelViewSet

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"


class AuditLogViewSet(GWModelViewSet):
    module = "audit"
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    search_fields = ["user_label", "object_repr", "extra", "model", "object_id"]
    filterset_fields = ["action", "module", "user", "model", "object_id"]
    date_filter_field = "created_at"
    scope_fields = ()
    http_method_names = ["get"]
