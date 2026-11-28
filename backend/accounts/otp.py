import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import OTPCode

OTP_TTL_MIN = 10
MAX_PER_HOUR = 5
MAX_ATTEMPTS = 5


def _hash(phone, code):
    return hmac.new(settings.SECRET_KEY.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


class OTPError(Exception):
    pass


def issue_otp(phone, purpose):
    since = timezone.now() - timedelta(hours=1)
    if OTPCode.objects.filter(phone=phone, purpose=purpose, created_at__gte=since).count() >= MAX_PER_HOUR:
        raise OTPError("Too many OTP requests. Please try again after some time.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    OTPCode.objects.filter(phone=phone, purpose=purpose, used=False).update(used=True)
    OTPCode.objects.create(phone=phone, purpose=purpose, code_hash=_hash(phone, code),
                           expires_at=timezone.now() + timedelta(minutes=OTP_TTL_MIN))
    from notifications.service import notify

    notify("otp", phone=phone, context={"otp": code, "minutes": OTP_TTL_MIN}, channels=["sms"])
    return code


def verify_otp(phone, purpose, code):
    otp = OTPCode.objects.filter(phone=phone, purpose=purpose, used=False).first()
    if not otp or otp.expires_at < timezone.now():
        raise OTPError("OTP expired. Please request a new one.")
    if otp.attempts >= MAX_ATTEMPTS:
        raise OTPError("Too many wrong attempts. Please request a new OTP.")
    otp.attempts += 1
    if not hmac.compare_digest(otp.code_hash, _hash(phone, (code or "").strip())):
        otp.save(update_fields=["attempts"])
        raise OTPError("Incorrect OTP.")
    otp.used = True
    otp.save(update_fields=["attempts", "used"])
    return True


def mark_verified(request, purpose, phone):
    request.session[f"otp:{purpose}:{phone}"] = timezone.now().timestamp()


def is_verified(request, purpose, phone, max_age_min=60):
    ts = request.session.get(f"otp:{purpose}:{phone}")
    return bool(ts and timezone.now().timestamp() - ts < max_age_min * 60)
