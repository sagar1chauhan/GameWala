from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from audit.service import audit_log
from core.permissions import ACTIONS, MODULES, SCOPES, IsStaffUser, has_perm, is_super_admin
from core.viewsets import GWModelViewSet

from .models import Role, RolePermission


class RoleSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default="")
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ["id", "name", "code", "parent", "parent_name", "description", "is_system", "panel", "user_count"]
        read_only_fields = ["is_system"]

    def get_user_count(self, obj):
        return obj.users.count()

    def validate(self, attrs):
        parent = attrs.get("parent")
        inst = self.instance
        if inst and parent and (parent.id == inst.id or parent.id in inst.descendant_ids()):
            raise serializers.ValidationError({"parent": "Parent cannot be the role itself or one of its children."})
        if inst and inst.code == "super_admin" and attrs.get("code", "super_admin") != "super_admin":
            raise serializers.ValidationError({"code": "Super Admin code cannot change."})
        return attrs


class RoleViewSet(GWModelViewSet):
    """View for anyone with roles:view; editing the matrix is Super Admin only (enforced below)."""

    module = "roles"
    queryset = Role.objects.select_related("parent").all()
    serializer_class = RoleSerializer
    search_fields = ["name", "code"]
    scope_fields = ()
    ordering = ["id"]

    def check_permissions(self, request):
        # staff managers need the role list to assign roles; editing still needs roles permissions
        if request.method == "GET" and self.action == "list" and has_perm(request.user, "staff", "view"):
            return
        super().check_permissions(request)

    def destroy(self, request, *args, **kwargs):
        role = self.get_object()
        if role.is_system:
            return Response({"detail": "System roles cannot be deleted. You can change their permissions."}, status=400)
        if role.users.exists():
            return Response({"detail": "Move the staff in this role to another role first."}, status=409)
        audit_log(request, "delete", role, module="roles")
        RolePermission.objects.filter(role=role).delete()
        role.delete()  # roles are configuration, not business data
        return Response(status=204)

    @action(detail=True, methods=["get", "put"])
    def matrix(self, request, pk=None):
        role = self.get_object()
        if request.method == "PUT":
            if not is_super_admin(request.user):
                return Response({"detail": "Only Super Admin can change permissions."}, status=403)
            if role.code == "super_admin":
                return Response({"detail": "Super Admin always has every permission."}, status=400)
            rows = request.data.get("permissions") or {}
            valid_modules = {m[0] for m in MODULES}
            before = {p.module: {"actions": p.actions, "scope": p.scope} for p in role.permissions.all()}
            with transaction.atomic():
                RolePermission.objects.filter(role=role).delete()
                for module, val in rows.items():
                    if module not in valid_modules:
                        continue
                    acts = [a for a in (val.get("actions") or []) if a in ACTIONS]
                    scope = val.get("scope") if val.get("scope") in SCOPES else "all"
                    if acts:
                        RolePermission.objects.create(role=role, module=module, actions=acts, scope=scope)
            audit_log(request, "permissions", role, module="roles", before=before, after=rows)
        data = {p.module: {"actions": p.actions, "scope": p.scope} for p in role.permissions.all()}
        return Response({"role": RoleSerializer(role).data, "permissions": data,
                         "modules": [{"code": c, "label": lbl, "group": g} for c, lbl, g in MODULES],
                         "actions": ACTIONS, "scopes": SCOPES})


@api_view(["GET"])
@permission_classes([IsStaffUser])
def modules(request):
    return Response({"modules": [{"code": c, "label": lbl, "group": g} for c, lbl, g in MODULES],
                     "actions": ACTIONS, "scopes": SCOPES})
