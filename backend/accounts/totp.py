"""Minimal RFC 6238 TOTP (Google Authenticator compatible) for optional Super Admin 2FA."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _code(secret, counter):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    h = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def verify(secret, code, window=1):
    if not secret or not code:
        return False
    counter = int(time.time() // 30)
    return any(hmac.compare_digest(_code(secret, counter + w), str(code).strip()) for w in range(-window, window + 1))


def provisioning_uri(secret, account, issuer="GameWala"):
    return f"otpauth://totp/{quote(issuer)}:{quote(account)}?secret={secret}&issuer={quote(issuer)}"
