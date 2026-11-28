"""SMS / email providers. Each returns (ok: bool, provider_ref: str, error: str)."""
import logging
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.utils.html import escape, linebreaks

from site_settings.integrations import get_config, get_mode

log = logging.getLogger("gamewala.notify")
TIMEOUT = 15


class MockSMS:
    name = "mock"

    def send(self, phone, text, dlt_template_id="", variables=None):
        log.info("[MOCK SMS] to=%s dlt=%s text=%s", phone, dlt_template_id, text)
        return True, "mock", ""


class MSG91SMS:
    """MSG91 Flow API (DLT template configured as a Flow in MSG91)."""

    name = "msg91"

    def __init__(self, cfg):
        self.cfg = cfg

    def send(self, phone, text, dlt_template_id="", variables=None):
        body = {"template_id": dlt_template_id, "short_url": "0",
                "recipients": [{"mobiles": f"91{phone}", **(variables or {})}]}
        r = requests.post("https://control.msg91.com/api/v5/flow/", json=body, timeout=TIMEOUT,
                          headers={"authkey": self.cfg.get("auth_key", ""), "accept": "application/json"})
        ok = r.status_code < 300 and '"type":"error"' not in r.text
        return ok, r.text[:120] if ok else "", "" if ok else r.text[:500]


class Fast2SMS:
    """Fast2SMS DLT route: message = DLT message id, variables_values pipe separated."""

    name = "fast2sms"

    def __init__(self, cfg):
        self.cfg = cfg

    def send(self, phone, text, dlt_template_id="", variables=None):
        values = "|".join(str(v) for v in (variables or {}).values())
        data = {"route": self.cfg.get("route") or "dlt", "sender_id": self.cfg.get("sender_id", ""),
                "message": dlt_template_id, "variables_values": values, "numbers": phone, "flash": "0"}
        r = requests.post("https://www.fast2sms.com/dev/bulkV2", data=data, timeout=TIMEOUT,
                          headers={"authorization": self.cfg.get("auth_key", "")})
        ok = r.status_code < 300 and '"return":true' in r.text.replace(" ", "")
        return ok, r.text[:120] if ok else "", "" if ok else r.text[:500]


class GenericHTTPSMS:
    """Any DLT gateway with a GET URL (e.g. yourbulksms / Dinstar). Configure url_template like:
    https://host/api?user=X&key={auth_key}&sender={sender_id}&to={phone}&msg={text}&templateid={dlt}"""

    name = "generic_http"

    def __init__(self, cfg):
        self.cfg = cfg

    def send(self, phone, text, dlt_template_id="", variables=None):
        tpl = self.cfg.get("url_template") or ""
        if not tpl:
            return False, "", "url_template not configured"
        url = tpl.format(auth_key=quote(self.cfg.get("auth_key", "")), sender_id=quote(self.cfg.get("sender_id", "")),
                         phone=phone, text=quote(text), dlt=quote(dlt_template_id or ""))
        r = requests.get(url, timeout=TIMEOUT)
        ok = r.status_code < 300
        return ok, r.text[:120] if ok else "", "" if ok else r.text[:500]


def sms_provider():
    if get_mode("sms") != "LIVE":
        return MockSMS(), "MOCK"
    cfg = get_config("sms")
    prov = (cfg.get("provider") or "msg91").lower()
    cls = {"msg91": MSG91SMS, "fast2sms": Fast2SMS, "generic_http": GenericHTTPSMS}.get(prov, MSG91SMS)
    return cls(cfg), "LIVE"


def send_email(to, subject, text, attachments=None):
    """attachments: list of (filename, bytes, mimetype)."""
    mode = get_mode("email")
    if mode != "LIVE":
        log.info("[MOCK EMAIL] to=%s subject=%s\n%s", to, subject, text[:500])
        return True, "mock", "", "MOCK"
    cfg = get_config("email")
    if (cfg.get("provider") or "").lower() == "brevo":
        return send_email_brevo(cfg, to, subject, text, attachments)
    conn = get_connection(
        backend="django.core.mail.backends.smtp.EmailBackend",
        host=cfg.get("host") or settings.EMAIL_HOST, port=int(cfg.get("port") or settings.EMAIL_PORT),
        username=cfg.get("username") or settings.EMAIL_HOST_USER,
        password=cfg.get("password") or settings.EMAIL_HOST_PASSWORD,
        use_tls=str(cfg.get("use_tls") if cfg.get("use_tls") not in (None, "") else settings.EMAIL_USE_TLS).lower()
        in ("1", "true", "yes"),
        timeout=20,
    )
    msg = EmailMultiAlternatives(subject, text, cfg.get("from_email") or settings.DEFAULT_FROM_EMAIL, [to], connection=conn)
    msg.attach_alternative(email_html(subject, text), "text/html")
    for name, content, mime in attachments or []:
        msg.attach(name, content, mime)
    msg.send(fail_silently=False)
    return True, "smtp", "", "LIVE"


def send_email_brevo(cfg, to, subject, text, attachments=None):
    """Brevo (Sendinblue) HTTPS API – works where SMTP ports are blocked (Render free plan).
    Sender address must be verified in Brevo → Senders."""
    import base64
    from email.utils import parseaddr

    name, addr = parseaddr(cfg.get("from_email") or settings.DEFAULT_FROM_EMAIL)
    body = {"sender": {"name": name or "GameWala", "email": addr or cfg.get("username") or settings.EMAIL_HOST_USER},
            "to": [{"email": to}], "subject": subject, "textContent": text, "htmlContent": email_html(subject, text)}
    if attachments:
        body["attachment"] = [{"name": n, "content": base64.b64encode(c).decode()} for n, c, _ in attachments]
    r = requests.post("https://api.brevo.com/v3/smtp/email", json=body, timeout=TIMEOUT,
                      headers={"api-key": cfg.get("api_key", ""), "accept": "application/json"})
    if r.status_code >= 300:
        return False, "", r.text[:500], "LIVE"
    return True, (r.json().get("messageId") or "brevo")[:120], "", "LIVE"


def email_html(subject, text):
    from site_settings.service import get_setting

    b = get_setting("business")
    logo = f'<img src="{escape(b.get("logo_url"))}" alt="" style="height:40px">' if b.get("logo_url") else ""
    return f"""<div style="font-family:Arial,sans-serif;background:#0f1117;padding:24px">
<div style="max-width:560px;margin:auto;background:#ffffff;border-radius:12px;overflow:hidden">
<div style="background:#12141c;padding:16px 20px;color:#fff;font-size:18px;font-weight:bold">{logo} {escape(b.get('shop_name'))}</div>
<div style="padding:20px;color:#1d1f27;font-size:14px;line-height:1.6"><h2 style="margin-top:0;font-size:18px">{escape(subject)}</h2>{linebreaks(escape(text))}</div>
<div style="padding:12px 20px;background:#f4f5f8;color:#666;font-size:12px">{escape(b.get('address_line1'))}, {escape(b.get('address_line2'))}, {escape(b.get('city'))} · {escape(b.get('phone'))}</div>
</div></div>"""