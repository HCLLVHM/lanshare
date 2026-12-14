"""TOTP (RFC 6238) helpers for optional two-factor authentication.

Stdlib only: base32 secret, HMAC-SHA1, 6 digits, 30 s step.  The server
stores the raw base32 secret in the SQLite user row; it is only readable by
an authenticated admin session that belongs to the same user.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30
DIGITS = 6


def generate_secret(length: int = 20) -> str:
    raw = secrets.token_bytes(max(10, int(length)))
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _key(secret: str) -> bytes:
    s = (secret or "").strip().replace(" ", "").upper()
    pad = "=" * ((8 - len(s) % 8) % 8)
    return base64.b32decode(s + pad, casefold=True)


def hotp(secret: str, counter: int, digits: int = DIGITS) -> str:
    msg = struct.pack(">Q", int(counter))
    digest = hmac.new(_key(secret), msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def totp(secret: str, at: float | None = None, step: int = STEP,
         digits: int = DIGITS) -> str:
    return hotp(secret, int((time.time() if at is None else at) // step), digits)


def verify(secret: str, code: str, at: float | None = None,
           window: int = 1, step: int = STEP, digits: int = DIGITS) -> bool:
    code = (code or "").strip().replace(" ", "")
    if not secret or not code.isdigit() or len(code) != digits:
        return False
    now = time.time() if at is None else at
    counter = int(now // step)
    for drift in range(-window, window + 1):
        if hmac.compare_digest(hotp(secret, counter + drift, digits), code):
            return True
    return False


def provisioning_uri(secret: str, username: str,
                     issuer: str = "LanShare") -> str:
    label = quote(f"{issuer}:{username}", safe="")
    params = (f"secret={secret}&issuer={quote(issuer, safe='')}"
              f"&algorithm=SHA1&digits={DIGITS}&period={STEP}")
    return f"otpauth://totp/{label}?{params}"
