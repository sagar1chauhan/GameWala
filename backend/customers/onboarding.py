"""Secure one-time profile link: random token (only SHA-256 stored), 48 h expiry, single use, resend limits."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

from core.crypto import sha256

from .models import Customer, OnboardingToken

LINK_HOURS = 48
MAX_LINKS_PER_DAY = 5
RESEND_COOLDOWN_SEC = 60


def create_link(customer: Customer, user=None, send=True):
    now = timezone.now()
    recent = OnboardingToken.objects.filter(customer=customer, created_at__gte=now - timedelta(days=1))
    if recent.count() >= MAX_LINKS_PER_DAY:
        raise Throttled(detail="Link already sent 5 times today. Try tomorrow or ask the customer to check SMS.")
    last = recent.first()
    if last and (now - last.created_at).total_seconds() < RESEND_COOLDOWN_SEC:
        raise Throttled(detail="Please wait a minute before sending the link again.")
    OnboardingToken.objects.filter(customer=customer, used_at__isnull=True).update(revoked=True)
    raw = secrets.token_urlsafe(32)
    OnboardingToken.objects.create(customer=customer, token_hash=sha256(raw), expires_at=now + timedelta(hours=LINK_HOURS),
                                   created_by=user if user and user.is_authenticated else None)
    link = f"{settings.FRONTEND_URL}/onboard/{raw}"
    if send:
        from notifications.service import notify

        notify("onboarding_link", customer=customer, context={"link": link}, related=f"customers.Customer:{customer.pk}")
    return link


def resolve(raw):
    tok = OnboardingToken.objects.select_related("customer").filter(token_hash=sha256(raw or "")).first()
    if not tok or tok.revoked:
        raise ValidationError({"detail": "This link is not valid. Please ask the shop to send a new link."})
    if tok.used_at:
        raise ValidationError({"detail": "This link was already used. Your profile is saved."})
    if tok.expires_at < timezone.now():
        raise ValidationError({"detail": "This link has expired. Please ask the shop to send a new link."})
    if tok.customer.is_deleted:
        raise ValidationError({"detail": "This link is not valid."})
    return tok
