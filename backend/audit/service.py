import logging

log = logging.getLogger("gamewala.audit")

SENSITIVE_KEYS = {"password", "secrets", "access_token", "api_key", "key_secret", "token", "totp_secret"}


def _scrub(data):
    if not isinstance(data, dict):
        return data
    return {k: ("***" if any(s in k.lower() for s in SENSITIVE_KEYS) else v) for k, v in data.items()}


def diff_dict(before, after):
    b, a = {}, {}
    for k in set(before) | set(after):
        if before.get(k) != after.get(k):
            b[k], a[k] = before.get(k), after.get(k)
    return b, a


def audit_log(request, action, obj=None, module="", before=None, after=None, extra=""):
    from core.middleware import client_ip, get_current_request

    from .models import AuditLog

    request = request or get_current_request()
    user = getattr(request, "user", None) if request else None
    if user is not None and not user.is_authenticated:
        user = None
    try:
        AuditLog.objects.create(
            user=user,
            user_label=(user.get_full_name() or user.username) if user else "system",
            action=action,
            module=module or "",
            model=obj._meta.label if obj is not None else "",
            object_id=str(obj.pk) if obj is not None else "",
            object_repr=str(obj)[:255] if obj is not None else "",
            before=_scrub(before),
            after=_scrub(after),
            extra=str(extra or "")[:2000],
            ip=client_ip(request) if request else None,
            user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request else ""),
        )
    except Exception:  # never break a business action because of audit
        log.exception("audit log failed")


def pii_access(request, what, obj=None):
    """Log reading of sensitive data (salary, GSTIN, phone exports)."""
    audit_log(request, "pii_view", obj, module="audit", extra=what)
