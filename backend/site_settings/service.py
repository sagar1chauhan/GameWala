import copy

from django.core.cache import cache

from .defaults import DEFAULTS


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def get_setting(key):
    cached = cache.get(f"gw_setting:{key}")
    if cached is not None:
        return cached
    from .models import Setting

    row = Setting.objects.filter(key=key).first()
    val = _merge(DEFAULTS.get(key, {}), row.value if row else {})
    cache.set(f"gw_setting:{key}", val, 60)
    return val


def set_setting(key, value):
    from .models import Setting

    row, _ = Setting.objects.get_or_create(key=key)
    row.value = _merge(row.value or {}, value)
    row.save()
    cache.delete(f"gw_setting:{key}")
    return get_setting(key)


def public_settings():
    b = get_setting("business")
    s = get_setting("store")
    return {
        "business": {k: b.get(k) for k in ("shop_name", "tagline", "address_line1", "address_line2", "city", "state",
                                             "pincode", "phone", "alt_phone", "email", "whatsapp_number", "logo_url",
                                             "favicon_url", "map_embed_url", "business_hours", "socials", "gstin",
                                             "footer_note")},
        "store": {k: s.get(k) for k in ("razorpay_enabled", "manual_upi_enabled", "bank_transfer_enabled", "cod_enabled",
                                          "cod_max_order", "free_shipping_above", "flat_shipping", "trust_badges",
                                          "announcement")},
    }
