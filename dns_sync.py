"""局域网域名：AdGuard Home DNS 重写 + 客户端 hosts 脚本。

AdGuard Home 只对“把 AG 当 DNS 的客户端”生效，它不是 mDNS 广播。
没有 AG 时，客户端可用生成的 hosts 脚本（Windows）把域名固定到本机 IP。
"""
import base64
import json
import re
import os
import socket
import time
import urllib.error
import urllib.request


def _auth(user: str, password: str) -> str:
    raw = f"{user}:{password}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def _request(cfg, path: str, payload=None, timeout: float = 6.0):
    base = (getattr(cfg, "adguard_url", "") or "").strip().rstrip("/")
    if not base:
        raise RuntimeError("未配置 AdGuard Home 地址")
    if not base.startswith(("http://", "https://")):
        base = "http://" + base
    url = base + "/control/rewrite" + path
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 method="POST" if data else "GET")
    req.add_header("Content-Type", "application/json")
    user = getattr(cfg, "adguard_user", "") or ""
    pwd = getattr(cfg, "adguard_password", "") or ""
    if user or pwd:
        req.add_header("Authorization", _auth(user, pwd))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    return json.loads(body) if body.strip() else {}


def suggest_domain(hostname: str = "") -> str:
    """由电脑名生成一个建议域名，例如 yzlx-pc -> yzlx-pc.lan。"""
    raw = (hostname or socket.gethostname() or "").strip().lower()
    slug = re.sub(r"[^a-z0-9-]+", "-", raw).strip("-") or "lanshare"
    return slug + ".lan"


def guess_gateway_url(ip: str = "") -> str:
    """猜测同网段网关上的 AdGuard Home 地址（默认 3000 端口）。"""
    ip = (ip or local_ip()).strip()
    parts = ip.split(".")
    if len(parts) == 4:
        return "http://%s.%s.%s.1:3000" % (parts[0], parts[1], parts[2])
    return ""


def list_rewrites(cfg):
    data = _request(cfg, "/list")
    return data if isinstance(data, list) else []


def sync_rewrite(cfg, ip: str = "", domain: str = ""):
    """确保 AG 中存在 domain -> ip 的 A 重写；返回 (ok, message)。"""
    domain = (domain or getattr(cfg, "adguard_domain", "") or "").strip()
    domain = domain.strip(".").lower()
    if not domain:
        return False, "未设置域名（例如 lanshare.lan）"
    if "." not in domain:
        return False, "域名需要带后缀，例如 lanshare.lan"
    ip = (ip or getattr(cfg, "lan_ip", "") or local_ip()).strip()
    try:
        items = list_rewrites(cfg)
    except Exception as e:
        return False, f"连接 AdGuard Home 失败：{e}"
    for it in items:
        if str(it.get("domain", "")).lower() == domain:
            if str(it.get("answer", "")).strip() == ip:
                return True, f"已存在：{domain} → {ip}"
            try:
                _request(cfg, "/delete",
                         {"domain": it.get("domain"), "answer": it.get("answer")})
            except Exception as e:
                return False, f"替换旧记录失败：{e}"
    try:
        _request(cfg, "/add", {"domain": domain, "answer": ip})
    except Exception as e:
        return False, f"写入 AdGuard Home 失败：{e}"
    return True, f"已同步：{domain} → {ip}"


def configure_domain(cfg, domain: str = "", ip: str = "",
                     hosts_path: str = ""):
    """一键配置：优先写 AdGuard；失败则生成 hosts 脚本并退回 IP 显示。

    返回 (mode, message, hosts_path)，mode 为 "ag" 或 "hosts"。
    """
    domain = (domain or getattr(cfg, "public_host", "")
              or suggest_domain()).strip().strip("/").lower()
    if domain and "." not in domain:
        domain += ".lan"
    ip = (ip or getattr(cfg, "lan_ip", "") or local_ip()).strip()
    if domain:
        cfg.adguard_domain = domain
    ok, msg = (False, "未配置 AdGuard Home")
    if (getattr(cfg, "adguard_url", "") or "").strip():
        ok, msg = sync_rewrite(cfg, ip, domain)
    if ok:
        cfg.public_host = domain
        cfg.save()
        return "ag", msg, ""
    cfg.public_host = ""
    cfg.save()
    target = hosts_path or os.path.join(os.path.expanduser("~"), "Desktop",
                                        "LanShare-hosts.bat")
    write_hosts_bat(target, domain or suggest_domain(), ip)
    return "hosts", msg, target


def test(cfg):
    try:
        items = list_rewrites(cfg)
        return True, f"连接成功，已有 {len(items)} 条重写"
    except Exception as e:
        return False, f"连接失败：{e}"


def hosts_bat(domain: str, ip: str) -> str:
    """Windows 客户端一键 hosts 脚本（需右键管理员运行）。"""
    domain = (domain or "").strip().strip(".") or "lanshare.lan"
    ip = (ip or "").strip() or local_ip()
    return f"""@echo off
chcp 65001 >nul
net session >nul 2>&1
if errorlevel 1 (
  echo Please run this file as administrator.
  pause
  exit /b 1
)
set "HOSTS=%SystemRoot%\\System32\\drivers\\etc\\hosts"
findstr /C:" {domain}" "%HOSTS%" >nul 2>&1
if not errorlevel 1 (
  echo Entry already exists: {domain}
) else (
  echo {ip} {domain}>>"%HOSTS%"
  echo Added: {ip} {domain}
)
ipconfig /flushdns >nul
echo Done. Open http://{domain}/
pause
"""


def write_hosts_bat(path: str, domain: str, ip: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(hosts_bat(domain, ip))
    return path


def local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"
