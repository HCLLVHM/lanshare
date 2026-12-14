"""本机进入 PIN：只用于锁定桌面界面，不替代账号密码。"""
import base64
import hashlib
import hmac
import os

ITERATIONS = 200_000


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def set_pin(pin: str) -> str:
    pin = (pin or "").strip()
    if len(pin) < 4:
        raise ValueError("PIN 至少 4 位")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt,
                                ITERATIONS, dklen=32)
    return "pbkdf2_sha256$%d$%s$%s" % (
        ITERATIONS, _b64(salt), _b64(digest))


def verify_pin(stored: str, pin: str) -> bool:
    try:
        algo, iters, salt, digest = (stored or "").split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        n = int(iters)
        if n < 50_000 or n > 2_000_000:
            return False
        calc = hashlib.pbkdf2_hmac("sha256", (pin or "").encode("utf-8"),
                                  _unb64(salt), n, dklen=32)
        return hmac.compare_digest(calc, _unb64(digest))
    except (ValueError, TypeError):
        return False
