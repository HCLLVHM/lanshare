"""Optional LDAP / Active Directory authentication.

`ldap3` is not bundled.  Install it (``python -m pip install ldap3``) and
enable ``ldap_enabled`` in server_config.json to use this adapter.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LDAPConfig:
    enabled: bool = False
    url: str = ""
    base_dn: str = ""
    bind_dn: str = ""
    bind_password: str = ""
    user_filter: str = "(sAMAccountName={user})"
    attr_username: str = "sAMAccountName"
    attr_display: str = "displayName"
    start_tls: bool = False
    timeout: int = 5


def load_config(cfg) -> LDAPConfig:
    return LDAPConfig(
        enabled=bool(getattr(cfg, "ldap_enabled", False)),
        url=str(getattr(cfg, "ldap_url", "") or ""),
        base_dn=str(getattr(cfg, "ldap_base_dn", "") or ""),
        bind_dn=str(getattr(cfg, "ldap_bind_dn", "") or ""),
        bind_password=str(getattr(cfg, "ldap_bind_password", "") or ""),
        user_filter=str(getattr(cfg, "ldap_user_filter", "")
                        or "(sAMAccountName={user})"),
        attr_username=str(getattr(cfg, "ldap_attr_username", "")
                          or "sAMAccountName"),
        attr_display=str(getattr(cfg, "ldap_attr_display", "")
                         or "displayName"),
        start_tls=bool(getattr(cfg, "ldap_start_tls", False)),
        timeout=int(getattr(cfg, "ldap_timeout", 5) or 5),
    )


def _escape(value: str) -> str:
    """RFC 4515 filter escaping."""
    out = []
    for ch in str(value):
        if ch in "\\*()\x00":
            out.append("\\" + format(ord(ch), "02x"))
        else:
            out.append(ch)
    return "".join(out)


def authenticate(username: str, password: str, conf: LDAPConfig):
    """Return ``(info, error)``.  Never raise for network/config problems."""
    if not conf.enabled:
        return None, "LDAP 未启用"
    if not username or not password:
        return None, "用户名或密码为空"
    if not conf.url or not conf.base_dn:
        return None, "LDAP URL 或 Base DN 未配置"
    try:
        import ldap3
    except ImportError:
        return None, "缺少 ldap3：python -m pip install ldap3"
    try:
        server = ldap3.Server(conf.url, get_info=ldap3.NONE,
                              connect_timeout=max(1, conf.timeout))
        conn = ldap3.Connection(server, user=conf.bind_dn or None,
                                password=conf.bind_password or None,
                                auto_bind=True, receive_timeout=max(1, conf.timeout))
        if conf.start_tls:
            conn.start_tls()
        flt = conf.user_filter.replace("{user}", _escape(username))
        conn.search(conf.base_dn, flt,
                    attributes=[conf.attr_username, conf.attr_display])
        if not conn.entries:
            return None, "LDAP 中找不到该用户"
        entry = conn.entries[0]
        dn = entry.entry_dn
        display = ""
        try:
            display = str(entry[conf.attr_display].value or "")
        except Exception:
            pass
        user_conn = ldap3.Connection(server, user=dn, password=password,
                                     auto_bind=True,
                                     receive_timeout=max(1, conf.timeout))
        user_conn.unbind()
        conn.unbind()
        return {"username": username, "display_name": display or username}, ""
    except Exception as exc:  # ldap3 exceptions and socket errors
        return None, str(exc)[:160]
