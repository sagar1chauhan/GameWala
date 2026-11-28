"""Central notification service: decides channels per event (Admin → Settings → Notifications),
renders templates, logs every message (Dev Outbox in MOCK mode) and sends via providers."""
import logging
import re

from django.conf import settings
from django.utils import timezone

from core.taskq import task
from site_settings.service import get_setting

from .defaults import DEFAULT_TEMPLATES
from .models import MessageLog, Notification, Template

log = logging.getLogger("gamewala.notify")
VAR_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def render(text, ctx):
    return VAR_RE.sub(lambda m: str(ctx.get(m.group(1), "")), text or "")


def base_context():
    b = get_setting("business")
    return {"shop_name": b.get("shop_name"), "shop_phone": b.get("phone"),
            "shop_address": f"{b.get('address_line1')}, {b.get('address_line2')}, {b.get('city')}",
            "site": settings.FRONTEND_URL}


def _template(event, channel):
    t = Template.objects.filter(event=event, channel=channel, is_active=True).first()
    d = DEFAULT_TEMPLATES.get(event, {})
    if t:
        return t.subject, t.body, t
    if channel == "email":
        return d.get("email_subject", event.replace("_", " ").title()), d.get("email") or d.get("sms", ""), None
    return "", d.get(channel) or d.get("sms", ""), None


def notify(event, *, phone=None, email=None, user=None, customer=None, context=None, channels=None,
           attach=None, related="", marketing=False):
    """Queue messages for an event. `attach` = {"type": "invoice", "id": 5} regenerates a PDF at send time."""
    ctx = {**base_context(), **(context or {})}
    if customer is not None:
        phone = phone or customer.phone
        email = email or customer.email
        ctx.setdefault("customer_name", customer.name or "Customer")
        ctx.setdefault("customer_phone", customer.phone)
    if channels is None:
        channels = get_setting("notifications").get("events", {}).get(event, [])
    logs = []
    for ch in channels:
        if ch == "inapp":
            if user is not None:
                _, body, _ = _template(event, "inapp")
                Notification.objects.create(user=user, title=ctx.get("title") or event.replace("_", " ").title(),
                                            body=render(body, ctx), link=ctx.get("panel_link", ""))
            continue
        to = phone if ch in ("sms", "whatsapp") else email
        if not to:
            continue
        if customer is not None and marketing:
            if ch == "sms" and not customer.sms_opt_in:
                continue
            if ch == "whatsapp" and not customer.whatsapp_opt_in:
                continue
        if ch == "whatsapp" and customer is not None and not customer.whatsapp_opt_in:
            continue  # WhatsApp only to opted-in customers
        subject, body, tpl = _template(event, ch)
        payload = {"context": {k: str(v) for k, v in ctx.items()}, "attach": attach}
        if tpl:
            payload.update({"dlt": tpl.dlt_template_id, "vars": tpl.variables, "wa_name": tpl.wa_template_name,
                            "wa_lang": tpl.wa_language})
        m = MessageLog.objects.create(channel=ch, event=event, to=to, subject=render(subject, ctx)[:200],
                                      body=render(body, ctx), payload=payload, related=related)
        logs.append(m)
        deliver.delay(m.id)
    return logs


def _attachments(attach):
    if not attach:
        return []
    if attach.get("type") == "invoice":
        from billing.models import Invoice
        from billing.pdf import invoice_pdf_bytes

        inv = Invoice.all_objects.filter(pk=attach.get("id")).first()
        if inv:
            return [(f"{inv.number.replace('/', '-')}.pdf", invoice_pdf_bytes(inv), "application/pdf")]
    if attach.get("type") == "payslip":
        from hrm.models import Payslip
        from hrm.pdf import payslip_pdf_bytes

        ps = Payslip.objects.filter(pk=attach.get("id")).first()
        if ps:
            return [(f"payslip-{ps.run.month}.pdf", payslip_pdf_bytes(ps), "application/pdf")]
    return []


@task(bind=False)
def deliver(log_id):
    m = MessageLog.objects.filter(pk=log_id).first()
    if not m or m.status in ("sent", "delivered", "mock"):
        return
    m.attempts += 1
    ctx = (m.payload or {}).get("context", {})
    try:
        if m.channel == "sms":
            from .providers import sms_provider

            prov, mode = sms_provider()
            order = [v.strip() for v in (m.payload.get("vars") or "").split(",") if v.strip()]
            variables = {k: ctx.get(k, "") for k in order} if order else {}
            ok, ref, err = prov.send(m.to, m.body, m.payload.get("dlt", ""), variables)
            m.provider, m.mode = prov.name, mode
        elif m.channel == "email":
            from .providers import send_email

            ok, ref, err, mode = send_email(m.to, m.subject, m.body, _attachments(m.payload.get("attach")))
            m.provider, m.mode = "smtp", mode
        elif m.channel == "whatsapp":
            from whatsapp.service import send_transactional

            ok, ref, err, mode = send_transactional(m.to, m.body, m.payload.get("wa_name"), m.payload.get("wa_lang") or "en",
                                                    [ctx.get(k, "") for k in (m.payload.get("vars") or "").split(",") if k.strip()])
            m.provider, m.mode = "meta", mode
        else:
            ok, ref, err = False, "", "unknown channel"
        if ok:
            m.status = "mock" if m.mode == "MOCK" else "sent"
            m.provider_ref = ref or ""
            m.sent_at = timezone.now()
            m.error = ""
        else:
            m.status, m.error = "failed", err or "failed"
    except Exception as e:  # network errors etc.
        log.exception("notification send failed")
        m.status, m.error = "failed", str(e)[:1000]
    m.save()


def notify_user(user, title, body="", link="", email_event=None, context=None):
    """In-app (and optional email) message to a staff member."""
    if not user:
        return
    Notification.objects.create(user=user, title=title[:200], body=body, link=link)
    if email_event and user.email:
        notify(email_event, email=user.email, context=context or {}, channels=["email"])


def notify_customer_status(event, obj, status, note=""):
    """Called by WorkflowMixin. Model provides notification_context(status) -> (event, ctx) or None."""
    customer = getattr(obj, "customer", None)
    if customer is None or not hasattr(obj, "notification_context"):
        return
    res = obj.notification_context(status, note)
    if not res:
        return
    ev, ctx = res
    notify(ev or event, customer=customer, context=ctx, related=f"{obj._meta.label}:{obj.pk}")
