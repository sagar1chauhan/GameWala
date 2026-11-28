"""Razorpay Orders API + signature checks (no SDK needed)."""
import hashlib
import hmac
import secrets

import requests

from site_settings.integrations import get_config, get_mode

API = "https://api.razorpay.com/v1"


def verify_payment_signature(order_id, payment_id, signature, key_secret):
    msg = f"{order_id}|{payment_id}".encode()
    expected = hmac.new((key_secret or "").encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def verify_webhook_signature(body: bytes, signature, webhook_secret):
    expected = hmac.new((webhook_secret or "").encode(), body, hashlib.sha256).hexdigest()
    return bool(webhook_secret) and hmac.compare_digest(expected, signature or "")


def mock_secret():
    from django.conf import settings

    return "mock-" + hashlib.sha256(settings.SECRET_KEY.encode()).hexdigest()[:24]


def create_order(amount_paise, receipt, notes=None):
    if get_mode("razorpay") != "LIVE":
        return {"id": "order_MOCK" + secrets.token_hex(6), "amount": amount_paise, "currency": "INR", "mock": True}, "MOCK"
    cfg = get_config("razorpay")
    r = requests.post(f"{API}/orders", auth=(cfg["key_id"], cfg["key_secret"]), timeout=20,
                      json={"amount": amount_paise, "currency": "INR", "receipt": receipt[:40], "notes": notes or {}})
    r.raise_for_status()
    return r.json(), "LIVE"


def refund(payment_id, amount_paise=None):
    if get_mode("razorpay") != "LIVE" or payment_id.startswith("pay_MOCK"):
        return {"id": "rfnd_MOCK" + secrets.token_hex(5), "mock": True}
    cfg = get_config("razorpay")
    body = {"amount": amount_paise} if amount_paise else {}
    r = requests.post(f"{API}/payments/{payment_id}/refund", auth=(cfg["key_id"], cfg["key_secret"]), json=body, timeout=20)
    r.raise_for_status()
    return r.json()


def key_secret():
    return get_config("razorpay").get("key_secret") if get_mode("razorpay") == "LIVE" else mock_secret()


def key_id():
    return get_config("razorpay").get("key_id") if get_mode("razorpay") == "LIVE" else "rzp_test_MOCK"
