from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from audit.service import audit_log
from core.permissions import IsStaffUser, has_perm

from .defaults import DEFAULTS, INTEGRATIONS
from .integrations import get_mode
from .models import IntegrationConfig
from .service import get_setting, public_settings, set_setting

SECTIONS = list(DEFAULTS.keys())


@api_view(["GET"])
@permission_classes([AllowAny])
def public(request):
    return Response(public_settings())


@api_view(["GET", "PUT"])
@permission_classes([IsStaffUser])
def section(request, key):
    if key not in SECTIONS:
        return Response({"detail": "Unknown section."}, status=404)
    if request.method == "GET":
        if not has_perm(request.user, "settings", "view"):
            return Response({"detail": "Not allowed."}, status=403)
        if key == "bank":
            from audit.service import pii_access

            pii_access(request, "bank settings")
        return Response(get_setting(key))
    if not has_perm(request.user, "settings", "edit"):
        return Response({"detail": "Not allowed."}, status=403)
    if key == "business" and request.data.get("gstin"):
        from core.india import is_valid_gstin

        if not is_valid_gstin(request.data["gstin"]):
            return Response({"detail": "GSTIN is not valid."}, status=400)
    before = get_setting(key)
    val = set_setting(key, request.data)
    audit_log(request, "settings", None, module="settings", before={key: before}, after={key: val})
    return Response(val)


def _integration_json(name):
    row = IntegrationConfig.objects.filter(name=name).first()
    spec = INTEGRATIONS[name]
    secrets = (row.secrets if row else {}) or {}
    return {
        "name": name, "mode": get_mode(name), "mode_source": "admin" if (row and row.mode) else "env",
        "provider": row.provider if row else "", "providers": spec["providers"],
        "config": (row.config if row else {}) or {}, "config_keys": spec["config"],
        "secret_keys": spec["secrets"],
        "secrets_set": {k: bool(secrets.get(k)) for k in spec["secrets"]},
    }


@api_view(["GET"])
@permission_classes([IsStaffUser])
def integrations(request):
    if not has_perm(request.user, "integrations", "view") and not has_perm(request.user, "settings", "view"):
        return Response({"detail": "Not allowed."}, status=403)
    return Response([_integration_json(n) for n in INTEGRATIONS])


@api_view(["PUT"])
@permission_classes([IsStaffUser])
def integration_update(request, name):
    if name not in INTEGRATIONS:
        return Response({"detail": "Unknown integration."}, status=404)
    if not has_perm(request.user, "integrations", "manage"):
        return Response({"detail": "Only Super Admin / allowed roles can change integrations."}, status=403)
    row, _ = IntegrationConfig.objects.get_or_create(name=name)
    mode = request.data.get("mode")
    if mode in ("MOCK", "LIVE", ""):
        row.mode = mode
    if "provider" in request.data:
        row.provider = str(request.data["provider"])[:40]
    spec = INTEGRATIONS[name]
    cfg = dict(row.config or {})
    for k in spec["config"]:
        if k in (request.data.get("config") or {}):
            cfg[k] = request.data["config"][k]
    row.config = cfg
    sec = dict(row.secrets or {})
    for k, v in (request.data.get("secrets") or {}).items():
        if k in spec["secrets"] and v not in (None, ""):
            sec[k] = v  # empty value keeps the old secret
    row.secrets = sec
    row.save()
    audit_log(request, "integration", row, module="integrations",
              after={"mode": row.mode, "provider": row.provider, "config": cfg, "secrets": "***"})
    return Response(_integration_json(name))
