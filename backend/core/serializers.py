from rest_framework import serializers


class UserNameField(serializers.Field):
    """Read-only display name for user FKs."""

    def __init__(self, **kwargs):
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def to_representation(self, value):
        if not value:
            return ""
        return value.get_full_name() or value.username


class GWSerializer(serializers.ModelSerializer):
    """Adds `created_by_name` and soft-delete info if present."""

    created_by_name = serializers.SerializerMethodField()

    def get_created_by_name(self, obj):
        u = getattr(obj, "created_by", None)
        return (u.get_full_name() or u.username) if u else ""
