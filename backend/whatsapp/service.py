"""Meta WhatsApp Cloud API client + inbox / campaign helpers. MOCK mode logs and simulates statuses."""
import hashlib
import hmac
import logging
import re
import secrets
from datetime import timedelta

import requests
from django.utils import timezone

from site_settings.integrations import get_config, get_mode

log = logging.getLogger("gamewala.whatsapp")
SESSION_HOURS = 24


def _cfg():
    c = get_config("whatsapp")
    c["api_version"] = c.get("api_version") or "v21.0"
    return c


def _url(path):
    return f"https://graph.facebook.com/{_cfg()['api_version']}/{path}"


def _headers():
    return {"Authorization": f"Bearer {_cfg().get('access_token', '')}", "Content-Type": "application/json"}


def _wa_number(phone):
    digits = re.sub(r"\D", "", phone or "")
    return digits if digits.startswith("91") and len(digits) == 12 else f"91{digits[-10:]}"


def is_mock():
    return get_mode("whatsapp") != "LIVE"


def _post(body):
    if is_mock():
        mid = "wamid.MOCK" + secrets.token_hex(8)
        log.info("[MOCK WHATSAPP] %s", body)
        return True, mid, ""
    r = requests.post(_url(f"{_cfg()['phone_number_id']}/messages"), json=body, headers=_headers(), timeout=20)
    if r.status_code >= 300:
        return False, "", r.text[:250]
    return True, (r.json().get("messages") or [{}])[0].get("id", ""), ""


def send_text(phone, text):
    return _post({"messaging_product": "whatsapp", "to": _wa_number(phone), "type": "text", "text": {"body": text[:4096]}})


def send_template(phone, name, language="en", params=None):
    comp = [{"type": "body", "parameters": [{"type": "text", "text": str(p)[:1000]} for p in params]}] if params else []
    return _post({"messaging_product": "whatsapp", "to": _wa_number(phone), "type": "template",
                  "template": {"name": name, "language": {"code": language}, "components": comp}})


def within_session(conv):
    return bool(conv and conv.last_inbound_at and conv.last_inbound_at > timezone.now() - timedelta(hours=SESSION_HOURS))


def get_conversation(phone, customer=None):
    from customers.models import Customer

    from .models import Conversation

    phone10 = re.sub(r"\D", "", phone)[-10:]
    conv, _ = Conversation.objects.get_or_create(phone=phone10)
    if not conv.customer_id:
        conv.customer = customer or Customer.objects.filter(phone=phone10).first()
        if conv.customer:
            conv.name = conv.customer.name
        conv.save()
    return conv


def record_out(conv, body, type_="text", wa_id="", status="sent", error="", user=None):
    from .models import WAMessage

    m = WAMessage.objects.create(conversation=conv, direction="out", type=type_, body=body, wa_message_id=wa_id,
                                 status=status, error=error, sent_by=user)
    conv.last_message_at, conv.last_message = timezone.now(), body[:255]
    conv.save(update_fields=["last_message_at", "last_message"])
    return m


def send_transactional(phone, text, template_name=None, language="en", params=None):
    """Used by the notification service. Inside 24 h session → free text; outside → approved template."""
    conv = get_conversation(phone)
    if within_session(conv) or (is_mock() and not template_name):
        ok, mid, err = send_text(phone, text)
        record_out(conv, text, "text", mid, "sent" if ok else "failed", err)
    elif template_name:
        ok, mid, err = send_template(phone, template_name, language, params)
        record_out(conv, f"[template {template_name}] {text}", "template", mid, "sent" if ok else "failed", err)
    else:
        return False, "", "Outside 24h window and no approved template mapped for this event", get_mode("whatsapp")
    return ok, mid, err, get_mode("whatsapp")


# ---------------------------------------------------------------- templates on Meta
def submit_template(t):
    if is_mock():
        t.status, t.meta_id = "pending", "MOCK" + secrets.token_hex(4)
        t.save()
        return t
    comps = []
    if t.header_text:
        comps.append({"type": "HEADER", "format": "TEXT", "text": t.header_text})
    body = {"type": "BODY", "text": t.body}
    if t.example_values:
        body["example"] = {"body_text": [t.example_values]}
    comps.append(body)
    if t.footer:
        comps.append({"type": "FOOTER", "text": t.footer})
    if t.buttons:
        comps.append({"type": "BUTTONS", "buttons": t.buttons})
    r = requests.post(_url(f"{_cfg()['waba_id']}/message_templates"), headers=_headers(), timeout=20,
                      json={"name": t.name, "language": t.language, "category": t.category, "components": comps})
    if r.status_code >= 300:
        t.status, t.rejection_reason = "rejected", r.text[:255]
    else:
        t.status, t.meta_id = (r.json().get("status") or "PENDING").lower(), r.json().get("id", "")
    t.save()
    return t


def sync_templates():
    from .models import WATemplate

    if is_mock():  # simulate Meta approving pending templates
        return WATemplate.objects.filter(status="pending").update(status="approved")
    r = requests.get(_url(f"{_cfg()['waba_id']}/message_templates"), headers=_headers(), params={"limit": 200}, timeout=20)
    r.raise_for_status()
    n = 0
    for row in r.json().get("data", []):
        n += WATemplate.objects.filter(name=row.get("name"), language=row.get("language")).update(
            status=(row.get("status") or "").lower()[:10], meta_id=row.get("id", ""),
            rejection_reason=(row.get("rejected_reason") or "")[:255])
    return n


def verify_signature(body: bytes, header: str):
    secret = _cfg().get("app_secret") or ""
    if not secret:
        return is_mock()
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


def handle_webhook(payload):
    from customers.models import Customer

    from .models import CampaignRecipient, WAMessage

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            v = change.get("value", {})
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in v.get("contacts", [])}
            for m in v.get("messages", []):
                phone = m.get("from", "")
                conv = get_conversation(phone)
                if names.get(phone) and not conv.name:
                    conv.name = names[phone]
                t = m.get("type", "text")
                body = (m.get("text") or {}).get("body") or (m.get("button") or {}).get("text") or \
                       ((m.get("interactive") or {}).get("button_reply") or {}).get("title") or f"[{t}]"
                media = (m.get(t) or {}).get("id", "") if t in ("image", "document", "audio", "video") else ""
                if not WAMessage.objects.filter(wa_message_id=m.get("id")).exists():
                    WAMessage.objects.create(conversation=conv, direction="in", type=t, body=body, media_url=media,
                                             wa_message_id=m.get("id", ""), status="received")
                conv.last_inbound_at = conv.last_message_at = timezone.now()
                conv.last_message, conv.unread, conv.status = body[:255], conv.unread + 1, "open"
                conv.save()
                if body.strip().upper() in ("STOP", "UNSUBSCRIBE"):
                    Customer.objects.filter(phone=conv.phone).update(whatsapp_opt_in=False)
                elif body.strip().upper() == "START":
                    Customer.objects.filter(phone=conv.phone).update(whatsapp_opt_in=True)
            for s in v.get("statuses", []):
                st, mid = s.get("status"), s.get("id")
                WAMessage.objects.filter(wa_message_id=mid).update(status=st)
                rec = CampaignRecipient.objects.filter(wa_message_id=mid).select_related("campaign").first()
                if rec and st in ("delivered", "read", "failed"):
                    order = ["queued", "sent", "delivered", "read"]
                    if st == "failed" or order.index(st) > order.index(rec.status if rec.status in order else "queued"):
                        rec.status = st
                        if st == "failed":
                            rec.error = str((s.get("errors") or [{}])[0].get("title", ""))[:255]
                        rec.save()
                        refresh_campaign_stats(rec.campaign)


def refresh_campaign_stats(c):
    from django.db.models import Count

    counts = dict(c.recipients.values_list("status").annotate(n=Count("id")))
    c.sent = counts.get("sent", 0) + counts.get("delivered", 0) + counts.get("read", 0)
    c.delivered = counts.get("delivered", 0) + counts.get("read", 0)
    c.read, c.failed, c.skipped = counts.get("read", 0), counts.get("failed", 0), counts.get("skipped", 0)
    c.total = sum(counts.values())
    c.save(update_fields=["sent", "delivered", "read", "failed", "skipped", "total"])


def build_recipients(c):
    from crm.segments import segment_queryset

    from .models import CampaignRecipient

    qs = segment_queryset(c.segment, c.segment_params)
    mapping = c.template.variable_mapping or []
    for cust in qs.iterator():
        variables = [str(getattr(cust, f, "") or "") for f in mapping]
        status = "queued" if cust.whatsapp_opt_in else "skipped"
        CampaignRecipient.objects.get_or_create(campaign=c, phone=cust.phone,
                                                defaults={"customer": cust, "variables": variables, "status": status})
    refresh_campaign_stats(c)


def run_campaign_batch(c):
    """Send up to throttle_per_minute messages. Called every minute by Celery beat / run_campaigns command."""
    from .models import CampaignRecipient

    if c.status not in ("scheduled", "running"):
        return 0
    if c.status == "scheduled":
        if c.scheduled_at and c.scheduled_at > timezone.now():
            return 0
        if c.template.status != "approved":
            return 0
        c.status, c.started_at = "running", timezone.now()
        c.save(update_fields=["status", "started_at"])
    batch = list(CampaignRecipient.objects.filter(campaign=c, status="queued", attempts__lt=3)[: c.throttle_per_minute])
    for r in batch:
        r.attempts += 1
        ok, mid, err = send_template(r.phone, c.template.name, c.template.language, r.variables)
        r.status, r.wa_message_id, r.error = ("sent", mid, "") if ok else ("queued" if r.attempts < 3 else "failed", "", err[:255])
        r.sent_at = timezone.now() if ok else None
        r.save()
        if ok:
            conv = get_conversation(r.phone, r.customer)
            record_out(conv, f"[campaign {c.name}] {c.template.body}", "template", mid)
            if is_mock():  # simulate delivery receipts
                r.status = "delivered" if secrets.randbelow(10) else "read"
                r.save(update_fields=["status"])
    if not CampaignRecipient.objects.filter(campaign=c, status="queued", attempts__lt=3).exists():
        c.status, c.finished_at = "completed", timezone.now()
        c.save(update_fields=["status", "finished_at"])
    refresh_campaign_stats(c)
    return len(batch)
