"""分享访问规则：Cookie 派生 + 允许的 IP 范围。"""
import hashlib
import hmac
import ipaddress
import re

SHARE_COOKIE_PREFIX = "ls_share_"


def cookie_name(token: str) -> str:
    return SHARE_COOKIE_PREFIX + hashlib.sha256(token.encode()).hexdigest()[:12]


def cookie_value(token: str, password_hash: str) -> str:
    """不落盘明文密码的分享授权凭证：token + 密码哈希的 HMAC 摘要。"""
    return hmac.new(token.encode(), password_hash.encode(),
                    hashlib.sha256).hexdigest()


def ip_allowed(info: dict, ip: str) -> bool:
    """按分享的 allow 字段判断这个 IP 能不能访问。"""
    mode = info.get("allow") or "any"
    if mode == "any":
        return True
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if mode == "lan":
        return addr.is_private
    for part in re.split(r"[,;\s]+", info.get("allow_ips") or ""):
        if not part:
            continue
        try:
            if "/" in part:
                if addr in ipaddress.ip_network(part, strict=False):
                    return True
            elif addr == ipaddress.ip_address(part):
                return True
        except ValueError:
            continue
    return False
