"""Single place to read integration mode/config/secrets.

Priority: Admin → Settings → Integrations (DB) > environment variable > default MOCK.
Env names follow `<NAME>_<KEY>` e.g. RAZORPAY_KEY_SECRET, SHIPROCKET_EMAIL, WHATSAPP_ACCESS_TOKEN."""
import os

from django.conf import settings

from .defaults import INTEGRATIONS


def _row(name):
    from .models import IntegrationConfig

    return IntegrationConfig.objects.filter(name=name).first()


def get_mode(name):
    row = _row(name)
    if row and row.mode:
        return row.mode
    return (settings.INTEGRATION_DEFAULTS.get(name) or "MOCK").upper()


def get_config(name):
    """Merged non-secret + secret values for providers."""
    row = _row(name)
    spec = INTEGRATIONS.get(name, {})
    out = {"provider": (row.provider if row and row.provider else os.environ.get(f"{name.upper()}_PROVIDER", ""))}
    for key in spec.get("config", []) + spec.get("secrets", []):
        val = None
        if row:
            val = (row.config or {}).get(key) if key in spec.get("config", []) else (row.secrets or {}).get(key)
        if val in (None, ""):
            val = os.environ.get(f"{name.upper()}_{key.upper()}", "").strip()
        out[key] = val
    return out


def is_live(name):
    return get_mode(name) == "LIVE"
