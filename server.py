"""HTTP 服务：多用户 + 分享 + admin。"""
import gzip
import hashlib
import hmac
import io
import ipaddress
import json
import os
import queue
import re
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
from html import escape as html_escape
import urllib.parse
import zipfile
from datetime import datetime
from functools import partial
from html import escape
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn

from audit import AuditLog
from auth import ConnectionLimiter, LoginThrottle, RateLimiter
from config import Config, CONFIG_FILE
from mdns import MdnsAdvertiser, local_ip
from metrics import Metrics
from ratelimit import effective_rate_mbps
from i18n import (LANGS as I18N_LANGS, js_lang_table, localize_html,
                  norm_lang, tr)
from mounts import MODE_DROP, MODE_RW, MountManager
from trash import Trash
import totp
from filemeta import FileMeta
from version import VERSION, BUILD, info as version_info
LOCAL_TICKET_TTL = 120
_LOCAL_TICKETS = {}
_LOCAL_LOCK = threading.Lock()


def issue_local_ticket(ttl=LOCAL_TICKET_TTL):
    """本机一次性登录票据：只能从 127.0.0.1/::1 使用，消费即失效。"""
    token = secrets.token_urlsafe(24)
    now = time.time()
    with _LOCAL_LOCK:
        for k in [k for k, v in _LOCAL_TICKETS.items() if v < now]:
            _LOCAL_TICKETS.pop(k, None)
        _LOCAL_TICKETS[token] = now + ttl
    return token


def consume_local_ticket(token):
    now = time.time()
    with _LOCAL_LOCK:
        exp = _LOCAL_TICKETS.pop(token, 0)
    return bool(exp and exp > now)


COOKIE_CLEAR = ("ls_token=; Path=/; Max-Age=0; "
                "Expires=Thu, 01 Jan 1970 00:00:00 GMT; "
                "HttpOnly; SameSite=Lax")
import dns_sync
from webdav import DAV_PREFIX, WebDavMixin
import tls as tls_mod
import upload_store as upstore
import activity_bus
import backup as backup_mod
import share_rules
import file_ops
import file_serve
import admin_report
from share import ShareManager
from file_requests import FileRequests
from nearby_store import NearbyStore
import manual
import discovery
import ldap_auth
from templates import (render_admin, render_drop, render_index,
                       render_login, render_mounts, render_preview,
                       render_setup, render_share_page, render_request, OFFLINE_HTML,
                   SERVICE_WORKER)
from thumbnails import ThumbnailCache
from users import UserDB
from utils import (classify_file, format_size, is_hidden, is_text_file,
                   parse_range, safe_path, sanitize_filename,
                   sanitize_relative_path, invalid_filename_reason,
                   invalid_relative_reason)

from paths import data_path

TMP_ROOT = os.environ.get("LANSHARE_TMP") or data_path("tmp")
UPLOAD_TMP = os.path.join(TMP_ROOT, "uploads")
THUMB_TMP = os.path.join(TMP_ROOT, "thumbs")
ZIP_TMP = os.path.join(TMP_ROOT, "zips")
ICON_TMP = os.path.join(TMP_ROOT, "icons")


def asset_file(name: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = os.path.join(base, "assets", name)
        if os.path.exists(p):
            return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "assets", name)


def configure_temp(cfg=None):
    """缓存目录：默认在程序目录下的 tmp/，配置了 temp_dir 就用配置的。

    以前用 tempfile.gettempdir()，在 Windows 上等于 C:/Users/.../Temp，
    用户选了 D 盘共享却看到 C 盘被占满，就是这个原因。
    """
    global TMP_ROOT, UPLOAD_TMP, THUMB_TMP, ZIP_TMP, ICON_TMP
    root = ""
    if cfg is not None:
        root = (getattr(cfg, "temp_dir", "") or "").strip()
    root = root or os.environ.get("LANSHARE_TMP") or data_path("tmp")
    TMP_ROOT = os.path.abspath(root)
    UPLOAD_TMP = os.path.join(TMP_ROOT, "uploads")
    THUMB_TMP = os.path.join(TMP_ROOT, "thumbs")
    ZIP_TMP = os.path.join(TMP_ROOT, "zips")
    ICON_TMP = os.path.join(TMP_ROOT, "icons")
    for d in (UPLOAD_TMP, THUMB_TMP, ZIP_TMP, ICON_TMP):
        os.makedirs(d, exist_ok=True)
    return TMP_ROOT


configure_temp()

TEXT_PREVIEW_EXTS = {"txt", "md", "py", "js", "ts", "html", "css", "json", "xml",
                     "yaml", "yml", "log", "csv", "ini", "conf", "sh", "bat",
                     "c", "cpp", "h", "java", "go", "rs", "sql"}
PREVIEW_TEXT_MAX_BYTES = 200 * 1024
TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
SHARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{10,64}$")
MAX_JSON_BODY = 1024 * 1024          # JSON 接口请求体上限
STREAM_CHUNK = 1024 * 1024           # 文件传输分块（1MB，减少 read/write 次数）
COPYRIGHT_HTML = (
    '<div style="text-align:center;color:var(--muted);font-size:12px;'
    'padding:18px 0 10px;opacity:.85">LanShare · v' + VERSION +
    ' · %%SERVER_DEVICE%%</div>')
SHARE_COOKIE_PREFIX = "ls_share_"
SHARE_COOKIE_TTL = 12 * 3600         # 分享密码通过后的授权有效期
STAGE_DIRNAME = ".lanshare_tmp"
_THUMB_SEM = threading.BoundedSemaphore(4)      # 分片暂存目录（放在目标共享目录里，避免跨盘复制）
CSP = ("default-src 'self'; img-src 'self' data: blob:; "
       "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; "
       "frame-ancestors 'self'")
STATUS_TEXT = {
    400: "请求有误", 401: "需要登录", 403: "没有权限", 404: "找不到",
    405: "方法不允许", 409: "冲突", 410: "已失效", 413: "内容过大",
    416: "范围无效", 429: "请求太频繁", 500: "服务器内部错误",
    503: "暂不可用",
}


def cache_stats():
    """返回缓存占用：{root, bytes, files, uploads, thumbs, zips, icons}。"""
    def usage(d):
        total, files = 0, 0
        if os.path.isdir(d):
            for root, _dirs, names in os.walk(d):
                for n in names:
                    try:
                        total += os.path.getsize(os.path.join(root, n))
                        files += 1
                    except OSError:
                        pass
        return total, files

    sizes = {}
    total, files = 0, 0
    for key, d in (("uploads", UPLOAD_TMP), ("thumbs", THUMB_TMP),
                   ("zips", ZIP_TMP), ("icons", ICON_TMP)):
        b, f = usage(d)
        sizes[key] = b
        total += b
        files += f
    return {"root": TMP_ROOT, "bytes": total, "files": files, **sizes}


def clean_cache(older_than=0):
    """清缓存。older_than>0 时只删这么久没动过的（默认全清）。"""
    now = time.time()
    freed = 0

    def drop(path):
        nonlocal freed
        if os.path.isdir(path):
            for root, _dirs, names in os.walk(path):
                for n in names:
                    try:
                        freed += os.path.getsize(os.path.join(root, n))
                    except OSError:
                        pass
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                freed += os.path.getsize(path)
            except OSError:
                pass
            try:
                os.remove(path)
            except OSError:
                pass

    for d in (THUMB_TMP, ZIP_TMP, ICON_TMP):
        if not os.path.isdir(d):
            continue
        for name in os.listdir(d):
            full = os.path.join(d, name)
            try:
                if older_than and now - os.path.getmtime(full) < older_than:
                    continue
            except OSError:
                continue
            drop(full)
    if os.path.isdir(UPLOAD_TMP):
        for name in os.listdir(UPLOAD_TMP):
            if name in ("hashes", "index"):
                continue
            full = os.path.join(UPLOAD_TMP, name)
            try:
                if older_than and now - os.path.getmtime(full) < older_than:
                    continue
            except OSError:
                continue
            drop(full)
    for d in (UPLOAD_TMP, THUMB_TMP, ZIP_TMP, ICON_TMP):
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            pass
    return freed


_share_cookie_name = share_rules.cookie_name
_share_cookie_value = share_rules.cookie_value


def _scandir_entries(path):
    """返回 (name, is_dir, stat_result)，stat 失败时 stat 为 None。

    比 listdir + isdir + stat 少一半系统调用，大目录下差别明显。
    """
    try:
        it = os.scandir(path)
    except OSError:
        return []
    out = []
    with it:
        for entry in it:
            try:
                st = entry.stat()
            except OSError:
                st = None
            try:
                is_dir = entry.is_dir()
            except OSError:
                is_dir = False
            out.append((entry.name, is_dir, st))
    return out


class ApiError(Exception):
    def __init__(self, status, message, extra=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra or {}


class LanShareHandler(WebDavMixin, SimpleHTTPRequestHandler):
    cfg: Config = None
    logs = None
    audit: AuditLog = None
    users_db: UserDB = None
    shares: ShareManager = None
    throttle: LoginThrottle = None
    rate_limiter: RateLimiter = None
    conn_limiter: ConnectionLimiter = None
    thumbs: ThumbnailCache = None
    mounts: MountManager = None
    trash: Trash = None
    file_requests: FileRequests = None
    metrics: Metrics = None
    mdns: MdnsAdvertiser = None
    bus = activity_bus.BUS
    start_time = time.time()

    server_version = f"LanSharePro/{VERSION}"
    protocol_version = "HTTP/1.1"   # 开启 keep-alive：一个目录页的几十个缩略图不再各开一条 TCP
    timeout = 120                   # 慢网络/暂停上传时，5MB 分片可能需要 >30 秒
    wbufsize = 64 * 1024            # 页面/JSON 的零碎写入合并，减少系统调用

    # ---------- 基础 ----------
    def setup(self):
        super().setup()
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP,
                                       socket.TCP_NODELAY, 1)
            self.connection.setsockopt(socket.SOL_SOCKET,
                                       socket.SO_KEEPALIVE, 1)
            # Wi-Fi 丢包/路由切换时更快发现死连接：10s 空闲后每 3s 探测
            if os.name == "nt" and hasattr(socket, "SIO_KEEPALIVE_VALS"):
                self.connection.ioctl(socket.SIO_KEEPALIVE_VALS,
                                      (1, 10000, 3000))
            else:
                for opt, val in (("TCP_KEEPIDLE", 30), ("TCP_KEEPINTVL", 10),
                                 ("TCP_KEEPCNT", 3)):
                    if hasattr(socket, opt):
                        self.connection.setsockopt(socket.IPPROTO_TCP,
                                                   getattr(socket, opt), val)
        except OSError:
            pass

    def log_message(self, fmt, *args):
        if self.logs:
            try:
                self.logs.put(f"{self.address_string()} - {fmt % args}")
            except Exception:
                pass

    def _publish(self, **event):
        try:
            if "device" not in event:
                s = self._session()
                if s and s.get("device"):
                    event["device"] = s["device"]
            self.bus.publish(**event)
        except Exception:
            pass

    def _log(self, m):
        if self.logs:
            try:
                self.logs.put(m)
            except Exception:
                pass

    def _send_json(self, status, data, extra_headers=None):
        if isinstance(data, dict) and isinstance(data.get("error"), str):
            data = dict(data)
            data["error"] = tr(data["error"], self._lang())
        body = json.dumps(data, ensure_ascii=False).encode()
        encoding = ""
        if len(body) > 256 and "gzip" in (
                self.headers.get("Accept-Encoding") or "").lower():
            try:
                body = gzip.compress(body, 5)
                encoding = "gzip"
            except Exception:
                encoding = ""
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _lang(self):
        cached = getattr(self, "_lang_cache", None)
        if cached:
            return cached
        lang = norm_lang(self._cookies().get("ls_lang")
                         or getattr(self.cfg, "language", "zh"))
        self._lang_cache = lang
        return lang

    def _server_device(self):
        name = (getattr(self.cfg, "device_name", "") or "").strip()
        return name or os.environ.get("COMPUTERNAME") or socket.gethostname()

    def _unique_dest(self, dest, source=""):
        """秒传落盘时按普通上传的规则避开重名（_1、_2…）。"""
        try:
            if source and os.path.abspath(dest) == os.path.abspath(source):
                return dest
        except OSError:
            pass
        if not os.path.exists(dest):
            return dest
        stem, ext = os.path.splitext(dest)
        n = 1
        while True:
            cand = f"{stem}_{n}{ext}"
            if not os.path.exists(cand):
                return cand
            n += 1

    def _langsel(self, floating=False):
        opts = "".join(f'<option value="{code}">{name}</option>'
                       for code, name in I18N_LANGS.items())
        sel = ('<select class="langsel" title="Language" onchange="'
               "location.href='/__lang__/'+this.value\">" + opts + "</select>")
        script = (
            '<script>(function(){var m=document.cookie.match('
            '/(?:^|; )ls_lang=([^;]+)/);var s=document.querySelector(".langsel");'
            'if(m&&s)s.value=m[1];})();</script>')
        if floating:
            return '<div class="langsel-float">' + sel + "</div>" + script
        return sel + script

    def _send_html(self, status, html, extra_headers=None,
                   cache_control="no-store", etag="", localize=True):
        lang = self._lang()
        html = html.replace("%%LANGSEL_FLOAT%%", self._langsel(floating=True))
        html = html.replace("%%LANGSEL%%", self._langsel())
        device_html = html_escape(self._server_device())
        if "</body>" in html and any(
                k in html for k in ('class="container"', "auth-wrap",
                                    'class="wrap"', 'class="manual-wrap"')):
            html = html.replace("</body>", COPYRIGHT_HTML + "</body>", 1)
        html = html.replace("%%VERSION%%", VERSION)
        html = html.replace("%%LOGIN_WAIT%%", tr("登录中…", lang))
        html = html.replace("%%LOGIN_BTN%%", tr("登录", lang))
        if localize:
            html = localize_html(html, lang)
        html = html.replace("%%I18N_JS%%", js_lang_table(lang))
        # 设备名在翻译之后写入，避免用户把设备名起成词表里的短语被误翻
        html = html.replace("%%SERVER_DEVICE%%", device_html)
        html = html.replace('<html lang="zh-CN"', '<html lang="%s"' % lang, 1)
        data = html.encode("utf-8")
        encoding = ""
        if len(data) > 1024 and "gzip" in (
                self.headers.get("Accept-Encoding") or "").lower():
            try:
                data = gzip.compress(data, 5)
                encoding = "gzip"
            except Exception:
                encoding = ""
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Language", lang)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Vary", "Accept-Encoding, Cookie")
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.send_header("Cache-Control", cache_control)
        if etag:
            self.send_header("ETag", etag)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", CSP)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_status(self, status, text="", extra_headers=None):
        """带本地化说明的错误页。

        注意：不能用 send_error(status, "中文") —— HTTP 状态行的 reason phrase 只能
        是 latin-1，中文会抛 UnicodeEncodeError，结果客户端一个字节都收不到。
        """
        lang = self._lang()
        reason = tr(STATUS_TEXT.get(status, "出错了"), lang)
        detail = tr(text, lang) if text else tr(
            STATUS_TEXT.get(status, ""), lang)
        body = (
            '<!doctype html><html lang="' + lang + '"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{status}</title>'
            '<style>body{font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;'
            'background:#f4f5f7;color:#111827;margin:0;display:flex;min-height:100vh;'
            'align-items:center;justify-content:center}'
            '.box{background:#fff;border:1px solid #e5e7eb;border-radius:16px;'
            'padding:32px 36px;max-width:420px;box-shadow:0 12px 32px rgba(0,0,0,.06)}'
            'h1{font-size:20px;margin:0 0 8px}p{color:#4b5563;margin:0 0 18px;line-height:1.6}'
            'a{color:#2563eb;text-decoration:none;font-weight:500}</style></head><body>'
            f'<div class="box"><h1>{status} · {escape(reason)}</h1>'
            f'<p>{escape(detail)}</p>'
            f'<a href="/">{escape(tr("返回根目录", lang))}</a>'
            '</div></body></html>'
        ).encode("utf-8")
        encoding = ""
        if len(body) > 1024 and "gzip" in (
                self.headers.get("Accept-Encoding") or "").lower():
            try:
                body = gzip.compress(body, 5)
                encoding = "gzip"
            except Exception:
                encoding = ""
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", CSP)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _content_length(self):
        try:
            return max(0, int(self.headers.get("Content-Length", 0) or 0))
        except ValueError:
            return 0

    def _drain_body(self, limit=4 * 1024 * 1024):
        """把没读完的请求体读掉，保持 keep-alive 连接干净。"""
        remaining = min(self._content_length(), limit)
        while remaining > 0:
            try:
                chunk = self.rfile.read(min(65536, remaining))
            except OSError:
                break
            if not chunk:
                break
            remaining -= len(chunk)

    def _read_json(self):
        n = self._content_length()
        if not n:
            return {}
        if n > MAX_JSON_BODY:
            self.close_connection = True
            raise ApiError(413, "请求体过大")
        raw = self.rfile.read(n)
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ApiError(400, "请求体不是合法 JSON")

    def _url_path(self):
        return urllib.parse.unquote(urllib.parse.urlparse(self.path).path)

    def _resolve(self, rel):
        full = self.mounts.resolve(rel)
        if full is None:
            raise ApiError(403, "禁止访问该路径")
        return full

    def _vpath(self, local):
        """本地绝对路径 → 虚拟路径（审计、分享记录都用这个）。"""
        return self.mounts.vpath_of_local(local) or local

    def _require_writable(self, vpath):
        mount = self.mounts.mount_of(vpath)
        if mount is None:
            raise ApiError(403, "未知的共享位置")
        session = self._session_or_guest() or {}
        if not mount.can_write(session.get("username") or "",
                               session.get("role") or ""):
            raise ApiError(403, "该账号没有此共享位置的写权限")
        if mount.drop:
            raise ApiError(403, "投递箱只接受上传，不能修改文件")
        if mount.readonly:
            raise ApiError(403, "该共享位置是只读的")
        return mount

    def _client_ip(self):
        return self.client_address[0]

    def _is_loopback(self):
        try:
            ip = ipaddress.ip_address(self._client_ip().split("%")[0])
        except ValueError:
            return False
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        return ip.is_loopback

    def _lan_blocked(self):
        if not getattr(self.cfg, "lan_only", True):
            return False
        try:
            ip = ipaddress.ip_address(self._client_ip().split("%")[0])
        except ValueError:
            return True
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if ip.is_loopback or ip.is_private or ip.is_link_local:
            return False
        if ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10"):
            return False
        return True

    def _serve_local_login(self, token, next_path="/"):
        if not self._is_loopback():
            return self._send_status(403, "本机登录只允许从这台电脑访问")
        if not consume_local_ticket(token):
            return self._send_status(403, "本机登录链接已失效，请在程序里重新打开浏览器")
        admins = [u for u in self.users_db.list_users()
                  if u.get("role") == "admin"]
        if not admins:
            self.send_response(303)
            self.send_header("Location", "/setup")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        user = admins[0]
        ttl = 7 * 86400
        tok = self.users_db.create_session(
            user["id"], ttl, ip=self._client_ip(), device="本机自动登录")
        try:
            self.audit.write(self._client_ip(), "login", user=user["username"],
                             detail="local-ticket")
        except Exception:
            pass
        self.send_response(303)
        self.send_header("Location",
                         next_path if next_path.startswith("/") and
                         not next_path.startswith("//") else "/")
        self.send_header("Set-Cookie",
                         f"ls_token={tok}; Path=/; Max-Age={ttl}; "
                         "HttpOnly; SameSite=Lax")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()


    def _scheme(self):
        return "https" if getattr(self, "_tls_active", False) else "http"

    def _public_base_url(self):
        """给分享链接用的局域网地址：优先固定域名，否则本机 IP。"""
        host = (getattr(self.cfg, "public_host", "") or "").strip().strip("/")
        if host:
            base = host if "://" in host else f"{self._scheme()}://{host}"
            parts = urllib.parse.urlsplit(base)
            netloc = parts.netloc
            if parts.port is None and self.cfg.port not in (80, 443):
                netloc += ":" + str(self.cfg.port)
            base = urllib.parse.urlunsplit(
                (parts.scheme, netloc, parts.path, parts.query, parts.fragment))
            return base.rstrip("/")
        return f"{self._scheme()}://{local_ip()}:{self.cfg.port}"

    # ---------- 会话 ----------
    def _cookies(self):
        cached = getattr(self, "_cookies_cache", None)
        if cached is not None:
            return cached
        out = {}
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k:
                out[k] = urllib.parse.unquote(v)
        self._cookies_cache = out
        return out

    def _get_token(self):
        return self._cookies().get("ls_token", "")

    def _session(self):
        token = self._get_token()
        if not token:
            return None
        cached = getattr(self, "_session_cache", None)
        if cached is not None and cached[0] == token:
            return cached[1]
        session = self.users_db.verify_session(token)
        self._session_cache = (token, session)
        return session

    def _session_hash(self):
        token = self._get_token()
        if not token:
            return ""
        return hashlib.sha256(token.encode()).hexdigest()

    def _cookie_secure(self):
        """HTTPS 时给认证 Cookie 加 Secure，防明文回传。"""
        return "; Secure" if getattr(self.cfg, "tls_enabled", False) else ""

    # ---------- 分享授权 ----------
    def _share_granted(self, token: str, info: dict) -> bool:
        """分享是否可访问：无密码、或带着正确的分享授权 Cookie。"""
        if not info:
            return False
        if not info.get("password_hash"):
            return True
        cookie = self._cookies().get(_share_cookie_name(token), "")
        expected = _share_cookie_value(token, info["password_hash"])
        return bool(cookie) and hmac.compare_digest(cookie, expected)

    def _share_set_cookie(self, token: str, info: dict) -> dict:
        exp = float(info.get("expires") or 0)
        max_age = max(60, int(exp - time.time())) if exp else SHARE_COOKIE_TTL
        return {
            "Set-Cookie":
                f"{_share_cookie_name(token)}="
                f"{_share_cookie_value(token, info['password_hash'])}; "
                f"Path=/__share__/{token}; HttpOnly; SameSite=Lax; "
                f"Max-Age={min(max_age, SHARE_COOKIE_TTL)}"
        }

    def _share_target(self, info: dict, sub: str):
        """把分享内的子路径解析成绝对路径，并保证不越出分享根。"""
        if not info:
            return None
        root = self.mounts.resolve(info.get("path") or "")
        if not root:
            return None
        if os.path.isfile(root):
            return root if not sub else None
        if not sub:
            return root
        target = safe_path(root, sub)
        return target

    def _guest(self):
        return {"id": 0, "username": tr("访客", self._lang()),
                "role": "guest"}

    def _same_origin(self) -> bool:
        """浏览器发起的写请求：Origin/Referer 的主机必须等于 Host。

        非浏览器客户端（curl、WebDAV、脚本）不带 Origin，照常放行。
        """
        origin = self.headers.get("Origin") or self.headers.get("Referer")
        if not origin:
            return True
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return True
        try:
            netloc = urllib.parse.urlparse(origin).netloc.lower()
        except ValueError:
            return False
        if not netloc:
            return True
        return netloc == host or netloc.split(":")[0] == host.split(":")[0]

    def _reject_cross_site(self) -> bool:
        if self._same_origin():
            return False
        self.close_connection = True
        self._send_status(403, "跨站请求被拒绝")
        return True

    def _session_or_guest(self):
        """没登录时，如果关闭了"必须登录"，按只读访客处理。"""
        session = self._session()
        if session:
            return session
        if not getattr(self.cfg, "require_login", True):
            return self._guest()
        return None

    def _require_auth(self, admin=False):
        s = self._session()
        if not s:
            raise ApiError(401, "未登录")
        if admin and s["role"] != "admin":
            raise ApiError(403, "需要管理员权限")
        return s

    def _can_write(self, session) -> bool:
        if self.cfg.readonly:
            return False
        if not session:
            return False
        return session["role"] in ("admin", "editor")

    # ---------- 连接限制 ----------
    def _rate_key(self) -> str:
        """限速按用户算；未登录（访客/分享）按 IP。"""
        try:
            session = self._session()
        except Exception:
            session = None
        if session and session.get("id"):
            return f"u{session['id']}"
        return "ip:" + self._client_ip()

    def _apply_rate(self):
        """白天/夜间两档限速：每次请求开始时同步一次。"""
        try:
            mbps = effective_rate_mbps(self.cfg)
            self.rate_limiter.set_rate(mbps * 1024 * 1024 // 8)
        except Exception:
            pass

    def handle_one_request(self):
        self._cookies_cache = None
        self._session_cache = None
        self._lang_cache = None
        self._apply_rate()
        ip = self._client_ip()
        if not self.conn_limiter.acquire(ip):
            try:
                self._send_json(503, {"error": "连接数超限"})
            except Exception:
                pass
            self.close_connection = True
            return
        self.metrics.inc("active_connections")
        try:
            super().handle_one_request()
        finally:
            self.metrics.inc("active_connections", -1)
            self.conn_limiter.release(ip)

    # ---------- GET ----------
    def do_GET(self):
        self.metrics.inc("requests_total")
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        try:
            if path.startswith("/__local__/"):
                qs = urllib.parse.parse_qs(parsed.query or "")
                nxt = (qs.get("next") or ["/"])[0]
                if not nxt.startswith("/") or nxt.startswith("//"):
                    nxt = "/"
                return self._serve_local_login(
                    path[len("/__local__/"):], nxt)
            if path == "/manifest.webmanifest":
                return self._serve_manifest()
            if path == "/favicon.ico":
                return self._serve_favicon()
            if path == "/sw.js":
                return self._serve_sw()
            if path == "/__offline__":
                body = OFFLINE_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            if path == "/manual":
                if not self._session() and getattr(self.cfg, "require_login", True):
                    self.send_response(303)
                    self.send_header("Location", "/login")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                return self._send_html(200, manual.render_manual(self._lang()),
                                       localize=False)
            if (path == DAV_PREFIX or path.startswith(DAV_PREFIX + "/")) \
                    and getattr(self.cfg, "webdav_enabled", True):
                return self._serve_dav_get()
            if path.startswith("/__icon__/"):
                return self._serve_app_icon(path[len("/__icon__/"):])
            if path == "/__metrics__":
                return self._serve_metrics()
            if path == "/__events__":
                session = self._session()
                if not session and getattr(self.cfg, "require_login", True):
                    return self._send_status(401, "需要登录")
                return self._serve_events()
            if path == "/version.json":
                return self._send_json(200, dict(
                    version_info(), uptime=int(time.time() - self.start_time),
                    mounts=len(self.mounts.all()),
                    device=self._server_device()))
            if path == "/healthz":
                return self._send_json(200, {
                    "status": "ok",
                    "version": self.server_version,
                    "build": BUILD,
                    "uptime": int(time.time() - self.start_time),
                    "mounts": len(self.mounts.all()),
                    "sessions": len(self.users_db.list_sessions()),
                })
            if path.startswith("/__api__/"):
                return self._handle_api(path, "GET", None)
            if path == "/admin":
                return self._serve_admin()
            if path == "/login":
                if self._session():
                    self.send_response(303)
                    self.send_header("Location", "/")
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                return self._send_html(200, render_login(lang=self._lang()))
            if path == "/logout":
                token = self._get_token()
                if token:
                    self.users_db.revoke_session(token)
                self.send_response(303)
                self.send_header("Location", "/login?logout=1")
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Set-Cookie", COOKIE_CLEAR)
                self.end_headers()
                return
            if path.startswith("/__request__/"):
                return self._serve_request_page(path)
            if path.startswith("/__share__/"):
                return self._serve_share_entry(path)
            if path.startswith("/__qr__/share/"):
                return self._serve_share_qr(path[len("/__qr__/share/"):])
            if path.startswith("/__lang__/"):
                return self._serve_lang_switch(path[len("/__lang__/"):])
            if path.startswith("/__thumb__/"):
                rel = path[len("/__thumb__/"):]
                if not self._session_or_guest() and \
                        not self._thumb_allowed_by_share(rel):
                    raise ApiError(401, "未登录")
                return self._serve_thumbnail(rel)
            if path.startswith("/__zip_download__/"):
                self._require_auth()
                return self._serve_zip_download(path[len("/__zip_download__/"):])
            if path.startswith("/__zip__/"):
                if not self._session_or_guest():
                    raise ApiError(401, "未登录")
                return self._serve_zip(path[len("/__zip__/"):])
            if path.startswith("/__preview__/"):
                if not self._session_or_guest():
                    raise ApiError(401, "未登录")
                return self._serve_preview(path[len("/__preview__/"):])

            # 认证
            if not self.users_db.has_users():
                return self._send_html(200, render_setup())
            session = self._session_or_guest()
            if not session:
                return self._send_html(401, render_login(lang=self._lang()))

            local = self._resolve(path)
            mount = self.mounts.mount_of(path)
            if mount is not None and not mount.can_read(
                    session.get("username") or "", session.get("role") or ""):
                return self._send_status(403, "该账号没有此共享位置的访问权限")
            if mount is not None and mount.drop:
                # 投递箱只允许"上传"，连列目录都只给上传页；下载一律拒绝
                root_vpath = self.mounts.vpath(mount).strip("/")
                if path.strip("/").rstrip("/") != root_vpath:
                    return self._send_status(403, "投递箱只接受上传，不能浏览或下载")
            if os.path.isdir(local):
                if not path.endswith("/"):
                    q = ("?" + parsed.query) if parsed.query else ""
                    self.send_response(301)
                    self.send_header("Location", path + "/" + q)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                return self.list_directory(local, path, session)
            if os.path.isfile(local):
                return self._serve_file(local, path, session)
            return self._send_status(404, "文件不存在")
        except ApiError as e:
            self._send_json(e.status, dict({"error": e.message}, **e.extra))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            self._log(f"[异常] {e}")
            try:
                self._send_status(500, f"内部错误: {e}")
            except Exception:
                pass

    # ---------- PWA ----------
    def _serve_manifest(self):
        body = json.dumps({
            "name": "LanShare Pro", "short_name": "LanShare",
            "start_url": "/", "display": "standalone",
            "background_color": "#fafafa", "theme_color": "#4f46e5",
            "icons": [
                {"src": "/__icon__/192", "sizes": "192x192", "type": "image/png"},
                {"src": "/__icon__/512", "sizes": "512x512", "type": "image/png"},
                {"src": "/__icon__/180", "sizes": "180x180", "type": "image/png"},
            ],
        }, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_sw(self):
        body = SERVICE_WORKER.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_app_icon(self, size_str):
        try:
            size = int(size_str)
            if size not in (180, 192, 512):
                raise ValueError
        except ValueError:
            return self.send_error(404)
        cache = os.path.join(ICON_TMP, f"icon_{size}.png")
        src = asset_file("logo.png")
        if not os.path.exists(cache) or os.path.getmtime(cache) < os.path.getmtime(src):
            try:
                from PIL import Image
                img = Image.open(src).convert("RGBA")
                img.resize((size, size), Image.LANCZOS).save(cache, "PNG")
            except Exception:
                return self.send_error(500)
        try:
            data = open(cache, "rb").read()
        except OSError:
            return self.send_error(500)
        self._send_binary(data, "image/png", cache_control="public, max-age=86400")

    def _serve_favicon(self):
        try:
            data = open(asset_file("lanshare.ico"), "rb").read()
        except OSError:
            return self.send_error(404)
        self._send_binary(data, "image/x-icon", cache_control="public, max-age=604800")

    def _send_binary(self, data, ctype, cache_control="public, max-age=86400"):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_events(self):
        q = self.bus.subscribe()
        if q is None:
            return self._send_status(503, "活动订阅已满，请稍后再试")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        started = time.time()
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while time.time() - started < 300:
                try:
                    ev = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(activity_bus.format_line(ev))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        finally:
            self.bus.unsubscribe(q)

    def _serve_metrics(self):
        # 指标里有共享目录、用户数等信息，只给本机或管理员看
        ip = self._client_ip()
        session = self._session()
        if ip not in ("127.0.0.1", "::1", "localhost") and not (
                session and session["role"] == "admin"):
            return self._send_status(403, "仅本机或管理员可访问")
        body = self.metrics.prometheus().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---------- Admin ----------
    def _serve_admin(self):
        try:
            self._require_auth(admin=True)
        except ApiError:
            return self._send_html(401, render_login(
                "管理后台", "请使用管理员账号登录"))
        return self._send_html(200, render_admin(self.cfg.theme))

    # ---------- 分享 ----------
    @staticmethod
    def _share_token_from(path: str):
        rest = path[len("/__share__/"):]
        token = rest.split("/", 1)[0].strip("/")
        return token if SHARE_TOKEN_RE.match(token) else ""

    @staticmethod
    def _within(root: str, path: str) -> bool:
        root_key = os.path.normcase(os.path.join(root, ""))
        return os.path.normcase(path).startswith(root_key) or \
            os.path.normcase(path) == os.path.normcase(root)

    def _thumb_allowed_by_share(self, rel: str) -> bool:
        """分享页面里的缩略图：带 ?s=<token> 且路径确实在该分享范围内。"""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        token = (q.get("s") or [""])[0]
        if not token:
            return False
        info = self.shares.get(token)
        if not info or not self._share_granted(token, info):
            return False
        root = self.mounts.resolve(info.get("path") or "")
        local = self.mounts.resolve(rel)
        if not root or not local or not os.path.isfile(local):
            return False
        # 目录分享：文件必须落在分享根里；单文件分享：只允许那一个文件
        if os.path.isdir(root):
            return self._within(root, local)
        return os.path.realpath(root) == os.path.realpath(local)

    def _share_ip_allowed(self, info) -> bool:
        return share_rules.ip_allowed(info, self._client_ip())

    def _serve_share_entry(self, path):
        token = self._share_token_from(path)
        if not token:
            return self.send_error(404)
        info = self.shares.get(token)
        if not info:
            return self._send_status(404, "分享已过期或不存在")
        if not self._share_ip_allowed(info):
            return self._send_status(403, "该分享仅限内网/指定 IP 访问")
        sub = path[len("/__share__/" + token):].strip("/")
        session = self._session()
        owner = bool(session) and (
            session.get("role") == "admin"
            or session.get("username") == info.get("owner"))
        if sub == "poster.png" and owner:
            return self._serve_share_poster(token, info)
        if not self._share_granted(token, info):
            return self._send_html(401, render_share_page("该分享受密码保护"))
        self.shares.mark_access(token, self._client_ip())
        self._publish(action="share", name=info.get("path", ""),
                      ip=self._client_ip())
        if sub == "poster.png":
            return self._serve_share_poster(token, info)
        local = self._share_target(info, sub)
        if not local or not os.path.exists(local):
            return self.send_error(404)
        # 打开分享落地页/目录/文件都算一次“查看”；文件下载另扣下载额度。
        if not owner and not self.shares.consume_view(token):
            return self._send_html(
                410, render_share_page("该分享的查看次数已用完"))
        if os.path.isdir(local):
            return self._serve_shared_dir(local, info["path"], sub, token)
        return self._serve_shared_file(local, info, token)

    def _serve_lang_switch(self, code):
        lang = norm_lang(code.strip("/").split("/")[0])
        ref = self.headers.get("Referer") or "/"
        parsed = urllib.parse.urlparse(ref)
        target = (parsed.path or "/")
        if parsed.query:
            target += "?" + parsed.query
        self.send_response(302)
        self.send_header("Location", target)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.send_header(
            "Set-Cookie",
            f"ls_lang={lang}; Path=/; Max-Age=31536000; SameSite=Lax")
        self.end_headers()

    def _serve_share_poster(self, token, info):
        """分享海报：二维码 + 链接 + 密码 + 有效期，直接下载 PNG。"""
        url = f"{self._public_base_url()}/__share__/{token}/"
        try:
            import qrcode
            from PIL import Image, ImageDraw, ImageFont
        except Exception:
            return self._send_status(503, "服务端缺少 qrcode/Pillow，无法生成海报")
        W, H = 900, 1200
        img = Image.new("RGB", (W, H), (10, 18, 34))
        d = ImageDraw.Draw(img)
        for y in range(H):
            t = y / (H - 1)
            d.line([(0, y), (W, y)], fill=(int(11 + 10 * t), int(20 + 26 * t),
                                           int(38 + 44 * t)))

        def font(size, bold=False):
            names = (["msyhbd.ttc", "msyh.ttc", "simhei.ttf"] if bold
                     else ["msyh.ttc", "simhei.ttf", "arial.ttf"])
            for name in names:
                try:
                    return ImageFont.truetype(
                        os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                                     "Fonts", name), size)
                except OSError:
                    continue
            return ImageFont.load_default()

        f_brand = font(38, True)
        f_sub = font(20)
        f_title = font(46, True)
        f_small = font(22)
        f_tiny = font(18)
        d.text((60, 56), "LanShare", font=f_brand, fill=(255, 255, 255))
        d.text((62, 104), "局域网分享", font=f_sub, fill=(147, 197, 253))

        # 文件名标题（超长截断）
        name = info.get("name") or os.path.basename(info.get("path", "")) or "文件"
        title = name if len(name) <= 22 else name[:21] + "…"
        d.text((60, 196), title, font=f_title, fill=(255, 255, 255))

        # 白色圆角卡片
        card = (60, 300, W - 60, H - 200)
        try:
            d.rounded_rectangle(card, radius=36, fill=(255, 255, 255))
        except Exception:
            d.rectangle(card, fill=(255, 255, 255))

        # 二维码
        import qrcode
        qr = qrcode.make(url).get_image().convert("RGB")
        qr = qr.resize((400, 400), Image.LANCZOS)
        img.paste(qr, ((W - 400) // 2, 350))

        caption = "扫码打开分享"
        d.text(((W - d.textlength(caption, font=f_small)) / 2, 770),
               caption, font=f_small, fill=(100, 116, 139))

        # 链接（每行 34 字符）
        text_y = 806
        lines = []
        rest = url
        while rest:
            if len(rest) <= 34:
                lines.append(rest)
                break
            cut = rest.rfind("/", 0, 34)
            if cut < 12:
                cut = 34
            else:
                cut += 1
            lines.append(rest[:cut])
            rest = rest[cut:]
        for line in lines:
            d.text(((W - d.textlength(line, font=f_small)) / 2, text_y),
                   line, font=f_small, fill=(30, 41, 59))
            text_y += 32

        # 密码 / 有效期（海报链接可带 ?pwd= 一次性显示，不落盘）
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        pwd = (q.get("pwd") or [""])[0].strip()[:64] or info.get("password") or ""
        if pwd:
            d.text((90, H - 150), "访问密码", font=f_tiny, fill=(100, 116, 139))
            d.text((190, H - 156), pwd, font=font(30, True), fill=(180, 83, 9))
        exp = float(info.get("expires") or 0)
        if exp:
            expiry = time.strftime("%Y-%m-%d %H:%M", time.localtime(exp))
            d.text((90, H - 100), f"有效期至 {expiry}", font=f_tiny,
                   fill=(100, 116, 139))
        else:
            d.text((90, H - 100), "永久有效", font=f_tiny, fill=(100, 116, 139))
        if info.get("max_downloads") == 1:
            d.text((300, H - 100), "一次性链接 · 下载 1 次后失效", font=f_tiny,
                   fill=(100, 116, 139))

        buf = io.BytesIO()
        img.save(buf, "PNG")
        data = buf.getvalue()
        filename = f"lanshare-poster-{token[:8]}.png"
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition",
                         f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_share_qr(self, token):
        """分享链接的二维码：手机扫一下就能打开（不依赖系统 mDNS）。"""
        token = token.strip("/").split("/")[0]
        if not SHARE_TOKEN_RE.match(token) or not self.shares.get(token):
            return self._send_status(404, "分享不存在")
        host = self.headers.get("Host") or f"{self.cfg.mdns_hostname}.local:{self.cfg.port}"
        url = f"{self._scheme()}://{host}/__share__/{token}/"
        try:
            import qrcode
            img = qrcode.make(url).get_image().convert("RGB")
        except Exception:
            return self._send_status(503, "服务端缺少 qrcode/Pillow，无法生成二维码")
        buf = io.BytesIO()
        img.save(buf, "PNG")
        data = buf.getvalue()
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=300")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_share_login(self, token, body):
        """POST /__share__/<token>/login：校验访问密码并发授权 Cookie。"""
        info = self.shares.get(token)
        if info and not self._share_ip_allowed(info):
            raise ApiError(403, "该分享仅限内网/指定 IP 访问")
        if not info:
            raise ApiError(404, "分享已过期或不存在")
        ip = self._client_ip()
        if self.throttle.is_locked(ip):
            raise ApiError(429, f"尝试过多，请 {self.throttle.lock_remaining(ip)} 秒后再试")
        password = (body or {}).get("password") or ""
        if not password or not self.shares.verify_password(token, password):
            self.throttle.failure(ip)
            self.audit.write(ip, "share_login", info["path"], result="fail")
            raise ApiError(401, "密码错误")
        self.throttle.success(ip)
        self.audit.write(ip, "share_login", info["path"])
        if not info.get("password_hash"):
            return self._send_json(200, {"ok": True})
        self._send_json(200, {"ok": True}, extra_headers=self._share_set_cookie(token, info))


    def _serve_request_page(self, path):
        token = path[len("/__request__/"):].strip("/")
        info = self.file_requests.get(token)
        if not info:
            return self._send_status(404, "请求链接不存在或已过期")
        html = render_request(token, info.get("title") or "文件请求箱",
                              "/" + (info.get("path") or ""), info.get("max_mb") or 2048,
                              self._lang())
        return self._send_html(200, html)

    def _serve_request_upload(self, path):
        token = path[len("/__request__/"):].split("/")[0]
        info = self.file_requests.get(token)
        if not info:
            return self._send_json(404, {"error": "请求链接不存在或已过期"})
        name = urllib.parse.unquote(self.headers.get("X-File-Name") or "")
        reason = invalid_filename_reason(name)
        if reason:
            return self._send_json(400, {"error": reason})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        max_bytes = int(info.get("max_mb") or 2048) * 1024 * 1024
        if n <= 0 or n > max_bytes:
            return self._send_json(413, {"error": "文件超过大小限制"})
        vdir = "/" + (info.get("path") or "").strip("/")
        self._require_writable(vdir)
        target_dir = self._resolve(vdir + "/")
        if not os.path.isdir(target_dir):
            return self._send_json(404, {"error": "目标目录不存在"})
        dest = self._unique_dest(os.path.join(target_dir, sanitize_filename(name)))
        tmp = dest + ".part"
        try:
            remaining = n
            with open(tmp, "wb") as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(262144, remaining))
                    if not chunk:
                        raise ApiError(400, "上传中断")
                    f.write(chunk)
                    remaining -= len(chunk)
            os.replace(tmp, dest)
        except ApiError:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        except OSError as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise ApiError(500, f"保存失败: {e}")
        vpath = self._vpath(dest)
        self.file_requests.record(token, n)
        self.audit.write(self._client_ip(), "request_upload", f"{token[:8]}:{name}")
        self._publish(action="upload", name=os.path.basename(dest),
                      size=n, path=vpath, user="request", device=info.get("title") or "请求箱")
        return self._send_json(200, {"ok": True, "name": os.path.basename(dest)})

    def _serve_shared_dir(self, local, root_rel, sub, token):
        entries = _scandir_entries(local)
        rel_dir = root_rel.rstrip("/")
        if sub:
            rel_dir += "/" + sub
        items = []
        for name, is_dir, st in entries:
            if is_hidden(name, os.path.join(local, name)):
                continue
            size = st.st_size if st else 0
            mtime = (datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                     if st else "-")
            cat = classify_file(name, is_dir)
            items.append({
                "name": name, "is_dir": is_dir, "size": 0 if is_dir else size,
                "size_str": "-" if is_dir else format_size(size),
                "mtime": mtime, "raw_mtime": st.st_mtime if st else 0,
                "icon": cat, "category": cat, "rel_path": rel_dir,
            })
        items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
        base_url = "/__share__/" + token + "/"
        if sub:
            base_url += urllib.parse.quote(sub) + "/"
        crumbs = [f'<a href="/__share__/{token}/">根目录</a>']
        acc = ""
        parts = [p for p in sub.split("/") if p]
        for i, p in enumerate(parts):
            acc += "/" + urllib.parse.quote(p)
            if i == len(parts) - 1:
                crumbs.append(f'<span class="current">{escape(p)}</span>')
            else:
                crumbs.append(
                    f'<a href="/__share__/{token}{acc}/">{escape(p)}</a>')
        html = render_index(
            title=f"分享 - {os.path.basename(local) or '根目录'}",
            share_name="共享链接",
            breadcrumbs='<span class="sep">/</span>'.join(crumbs),
            items=items, base_url=base_url,
            readonly=True, total_count=len(items),
            total_size=format_size(sum(i["size"] for i in items if not i["is_dir"])),
            thumbs_on=self.cfg.enable_thumbnails,
            theme=self.cfg.theme,
            username="分享访客", can_share=False, can_write=False,
            guest=True, share_token=token,
            upload_parallel=self.cfg.upload_parallel,
        )
        return self._send_html(200, html)

    def _take_share_download(self, token, info) -> bool:
        """下载次数配额：只在"从头开始下载"时计数，拖动进度/续传不扣。"""
        if not info.get("max_downloads"):
            return True
        rng = (self.headers.get("Range") or "").strip().lower()
        if rng and not rng.startswith("bytes=0-"):
            return True
        return self.shares.consume(token) is not None

    def _serve_shared_file(self, local, info, token):
        if not self._take_share_download(token, info):
            return self._send_html(410, render_share_page("该分享的下载次数已用完"))
        try:
            f = open(local, "rb")
        except OSError:
            return self.send_error(404)
        try:
            size = os.fstat(f.fileno()).st_size
            rng = parse_range(self.headers.get("Range", ""), size)
            ctype = self.guess_type(local)
            name = os.path.basename(local)
            if rng == "invalid":
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if rng:
                start, end = rng
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Type", ctype)
                self.end_headers()
                f.seek(start)
                self._pump(f, end - start + 1, self._client_ip())
            else:
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(size))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header(
                    "Content-Disposition",
                    f"attachment; filename*=UTF-8''{urllib.parse.quote(name)}")
                self.end_headers()
                self._pump(f, size, self._client_ip())
            self.metrics.inc("downloads_total")
            self.audit.write(self._client_ip(), "share_download",
                             self._vpath(local))
        finally:
            f.close()

    # ---------- 文件 / 目录 ----------
    def _serve_file(self, local, url_path, session):
        file_serve.serve_file(self, local, url_path, session)

    def _pump(self, f, length, ip):
        file_serve.pump(self, f, length, ip)

    def _serve_thumbnail(self, rel):
        if not self.cfg.enable_thumbnails:
            return self.send_error(404)
        local = self.mounts.resolve(rel)
        if not local or not os.path.isfile(local):
            return self.send_error(404)
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            size = int((q.get("w") or ["200"])[0])
        except (ValueError, TypeError):
            size = 200
        with _THUMB_SEM:
            thumb = self.thumbs.get_or_create(local, size)
        if not thumb:
            return self.send_error(404)
        etag = '"' + os.path.basename(thumb) + '"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        try:
            with open(thumb, "rb") as f:
                data = f.read()
        except OSError:
            return self.send_error(500)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("ETag", etag)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_preview(self, rel):
        local = self.mounts.resolve(rel.rstrip("/"))
        if not local or not os.path.isfile(local):
            return self.send_error(404)
        name = os.path.basename(local)
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        encoded = "/" + urllib.parse.quote(rel)
        if ext in {"jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "ico"}:
            body = render_preview("image", encoded)
        elif ext in {"mp4", "mkv", "avi", "mov", "webm"}:
            body = render_preview("video", encoded)
        elif ext in {"mp3", "wav", "flac", "ogg", "m4a", "aac"}:
            body = render_preview("audio", encoded)
        elif ext == "pdf":
            body = render_preview("pdf", encoded)
        elif ext in TEXT_PREVIEW_EXTS:
            try:
                with open(local, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read(PREVIEW_TEXT_MAX_BYTES)
                body = render_preview("text", escape(text))
            except OSError:
                body = render_preview("other", "")
        else:
            body = render_preview("other", "")
        self._send_html(200, body)

    def _serve_zip(self, rel):
        local = self.mounts.resolve(rel.rstrip("/"))
        if not local or not os.path.isdir(local):
            return self.send_error(404)
        name = os.path.basename(local) or "archive"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip", dir=ZIP_TMP)
        tmp.close()
        try:
            with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED,
                                 compresslevel=1, allowZip64=True) as zf:
                for root, dirs, files in os.walk(local):
                    dirs[:] = [d for d in dirs if not is_hidden(d, os.path.join(root, d))]
                    for fn in files:
                        if is_hidden(fn, os.path.join(root, fn)):
                            continue
                        full = os.path.join(root, fn)
                        try:
                            zf.write(full, os.path.relpath(full, local))
                        except OSError:
                            continue
            self._send_zip_file(tmp.name, f"{name}.zip", rel)
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    def _serve_zip_download(self, token):
        token = token.split("?")[0].split("/")[0]
        if not TOKEN_RE.match(token):
            return self.send_error(404)
        path = os.path.join(ZIP_TMP, token + ".zip")
        if not os.path.isfile(path):
            return self.send_error(404)
        name = "lan_share_" + token[:8] + ".zip"
        meta = path + ".name"
        if os.path.isfile(meta):
            try:
                name = open(meta, "r", encoding="utf-8").read().strip() or name
            except OSError:
                pass
        try:
            self._send_zip_file(path, name, "batch")
        finally:
            for p in (path, meta):
                try:
                    if os.path.exists(p):
                        os.remove(p)
                except OSError:
                    pass

    def _send_zip_file(self, path, name, target):
        try:
            size = os.path.getsize(path)
            f = open(path, "rb")
        except OSError:
            return self.send_error(500)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition",
                             f"attachment; filename*=UTF-8''{urllib.parse.quote(name)}")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            self._pump(f, size, self._client_ip())
            self.metrics.inc("downloads_total")
            self.audit.write(self._client_ip(), "download_zip", target)
        finally:
            f.close()

    def list_directory(self, local, url_path, session):
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        except ValueError:
            q = {}
        # 多挂载时根路径默认显示选择页；默认挂载本身用 /?mount=default 打开，
        # 否则有默认挂载时它的卡片指回 "/" 又会回到选择页。
        open_default = (q.get("mount") or [""])[0] in ("default", "1")
        if (url_path.strip("/") == "" and self.mounts.need_chooser()
                and self.mounts.default_mount is not None and not open_default):
            return self._serve_mount_chooser(session)

        mount = self.mounts.mount_of(url_path)
        if mount is not None and mount.drop:
            # 投递箱：只显示上传框，不列文件
            return self._send_html(200, render_drop(
                label=mount.label, base_url="/" + urllib.parse.quote(
                    mount.alias) + "/" if mount.alias else "/",
                theme=self.cfg.theme, username=session["username"]))

        entries = _scandir_entries(local)
        if not entries and not os.path.isdir(local):
            return self._send_status(404, "读取目录失败")

        page_size = 400
        try:
            offset = max(0, int((q.get("offset") or ["0"])[0]))
        except (ValueError, TypeError):
            offset = 0

        # 先用 scandir 结果算 ETag：命中 304 时省掉逐项格式化
        visible = [(n, d, st) for n, d, st in entries
                   if self.cfg.show_hidden or not is_hidden(n, os.path.join(local, n))]
        sig = hashlib.sha1()
        sig.update(f"{url_path}|{offset}|{self.cfg.show_hidden}|"
                   f"{self._lang()}|{self.filemeta.revision}|"
                   f"{session.get('id', 0)}|{session.get('role', '')}"
                   .encode("utf-8"))
        for name, is_dir, st in visible:
            sig.update(f"{name}|{is_dir}|{st.st_size if st else 0}|"
                       f"{st.st_mtime_ns if st else 0}".encode("utf-8",
                                                               "replace"))
        etag = '"' + sig.hexdigest()[:20] + '"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control",
                             "private, max-age=0, must-revalidate")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        rel_dir = url_path.strip("/")
        items = []
        for name, is_dir, st in visible:
            size = st.st_size if st else 0
            mtime = (datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                     if st else "-")
            cat = classify_file(name, is_dir)
            items.append({
                "name": name, "is_dir": is_dir, "size": 0 if is_dir else size,
                "size_str": "-" if is_dir else format_size(size),
                "mtime": mtime, "raw_mtime": st.st_mtime if st else 0,
                "icon": cat, "category": cat,
                "rel_path": rel_dir,
            })
        vdir = self.mounts.vpath_of_local(local)
        if vdir is None:
            vdir = ""
        for it in items:
            vp = (vdir.rstrip("/") + "/" + it["name"]).strip("/")
            try:
                it["meta"] = self.filemeta.get(vp)
            except Exception:
                it["meta"] = {}
        items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
        total_items = len(items)
        total_size_str = format_size(
            sum(i["size"] for i in items if not i["is_dir"]))
        more_href = ""
        if total_items > page_size:
            if offset + page_size < total_items:
                nxt = offset + page_size
                more_href = url_path + ("&" if "?" in url_path else "?") + \
                    f"offset={nxt}"
            items = items[offset:offset + page_size]

        base_url = url_path if url_path.endswith("/") else url_path + "/"
        crumbs = self._breadcrumbs(url_path)
        total_size = total_size_str
        lock = mount is not None and (mount.readonly or mount.drop)
        is_guest = not session.get("id")
        can_write = self._can_write(session) and not lock
        can_share = session["role"] in ("admin", "editor", "viewer") and not lock
        share_name = mount.label if mount else "共享"
        if self.mounts.need_chooser():
            crumb_home = '<a href="/">共享位置</a>'
            crumbs = crumb_home + ('<span class="sep">/</span>' + crumbs
                                   if crumbs else "")

        html = render_index(
            title=f"{share_name} - LanShare",
            share_name=share_name,
            breadcrumbs=crumbs, items=items, base_url=base_url,
            readonly=self.cfg.readonly or lock, total_count=total_items,
            total_size=total_size, thumbs_on=self.cfg.enable_thumbnails,
            theme=self.cfg.theme, username=session["username"],
            can_share=can_share, can_write=can_write, guest=is_guest,
            mounts=self.mounts.public_list() if self.mounts.need_chooser() else [],
            more_href=more_href,
            upload_parallel=self.cfg.upload_parallel,
            device_name=session.get("device", ""),
            discovery_enabled=getattr(self.cfg, "discovery_enabled", True),
            is_admin=session.get("role") == "admin",
        )
        self._send_html(200, html, etag=etag,
                        cache_control="private, max-age=0, must-revalidate")

    def _serve_mount_chooser(self, session):
        items = []
        for m in self.mounts.all():
            if not m.can_read(session.get("username") or "",
                              session.get("role") or ""):
                continue
            try:
                count = len(os.listdir(m.path)) if m.exists else 0
            except OSError:
                count = 0
            items.append({"mount": m, "count": count,
                          "url": ("/?mount=default" if not m.alias else
                                  "/" + urllib.parse.quote(m.alias) + "/")})
        if not items:
            return self._send_status(403, "没有可访问的共享位置")
        html = render_mounts(items, theme=self.cfg.theme,
                             username=session["username"],
                             readonly=self.cfg.readonly)
        self._send_html(200, html)

    def _breadcrumbs(self, url_path):
        parts = [p for p in url_path.strip("/").split("/") if p]
        out = []
        if not self.mounts.need_chooser():
            out.append('<a href="/">根目录</a>')
        acc = ""
        for i, p in enumerate(parts):
            acc += "/" + urllib.parse.quote(p)
            label = escape(p)
            if i == len(parts) - 1:
                out.append(f'<span class="current">{label}</span>')
            else:
                out.append(f'<a href="{acc}/">{label}</a>')
        return '<span class="sep">/</span>'.join(out)

    # ---------- POST ----------
    def do_POST(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        self.metrics.inc("requests_total")
        if self._reject_cross_site():
            return
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        try:
            if path.startswith("/__api__/"):
                return self._handle_api(path, "POST", None)
            if path.startswith("/__request__/") and path.endswith("/upload"):
                return self._serve_request_upload(path)
            if path.startswith("/__share__/"):
                token = self._share_token_from(path)
                rest = path[len("/__share__/" + token):].strip("/") if token else ""
                if token and rest == "login":
                    return self._serve_share_login(token, self._read_json())
                raise ApiError(404, "未知接口")
            session = self._require_auth()
            if not self._can_write(session):
                raise ApiError(403, "无写入权限")
            return self._handle_upload(session)
        except ApiError as e:
            # 出错时请求体可能没读完，关掉连接避免污染下一个请求
            self.close_connection = True
            self._send_json(e.status, dict({"error": e.message}, **e.extra))
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:
            self.close_connection = True
            self._log(f"[异常] {e}")
            try:
                self._send_json(500, {"error": str(e)})
            except Exception:
                pass

    def do_HEAD(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        self.metrics.inc("requests_total")
        if not hasattr(file_serve, "serve_file"):
            return self.send_error(501)
        path = urllib.parse.unquote(
            urllib.parse.urlparse(self.path).path)
        if (path == DAV_PREFIX or path.startswith(DAV_PREFIX + "/")) \
                and getattr(self.cfg, "webdav_enabled", True):
            return WebDavMixin.do_HEAD(self)
        try:
            session = self._session_or_guest()
            if not session:
                return self._send_status(401, "需要登录")
            local = self._resolve(path)
            if local and os.path.isfile(local):
                return file_serve.serve_file(self, local, path, session,
                                             head_only=True)
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except ApiError as e:
            self._send_status(e.status, e.message)

    def do_DELETE(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        self.metrics.inc("requests_total")
        if self._reject_cross_site():
            return
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if (path == DAV_PREFIX or path.startswith(DAV_PREFIX + "/")) \
                and getattr(self.cfg, "webdav_enabled", True):
            return self.do_DELETE_DAV()
        try:
            if path.startswith("/__api__/"):
                return self._handle_api(path, "DELETE", None)
            raise ApiError(404, "未知接口")
        except ApiError as e:
            self.close_connection = True
            self._send_json(e.status, dict({"error": e.message}, **e.extra))
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:
            self.close_connection = True
            self._log(f"[异常] {e}")
            try:
                self._send_json(500, {"error": str(e)})
            except Exception:
                pass

    def do_MOVE(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        if getattr(self.cfg, "webdav_enabled", True):
            return self.do_MOVE_DAV(copy=False)
        return self.send_error(405)

    def do_COPY(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        if getattr(self.cfg, "webdav_enabled", True):
            return self.do_MOVE_DAV(copy=True)
        return self.send_error(405)

    def _serve_dav_get(self):
        user = self._dav_require()
        if user is None:
            return
        rel = self._dav_rel()
        if not rel:
            return self._dav_write(
                200, b"LanShare WebDAV. Map http://host:port/dav/",
                "text/plain; charset=utf-8")
        mount, vp, local = self._dav_resolve(rel)
        if mount is None or not local or not os.path.exists(local):
            return self._dav_write(404, b"Not found", "text/plain")
        if os.path.isdir(local):
            try:
                names = sorted(os.listdir(local))
            except OSError:
                names = []
            rows = "".join(f"<li>{escape(n)}</li>" for n in names)
            body = ("<!doctype html><meta charset='utf-8'><title>" +
                    escape(os.path.basename(local)) + "</title><ul>" + rows +
                    "</ul>").encode("utf-8")
            return self._dav_write(200, body, "text/html; charset=utf-8")
        return self._dav_serve_file(local, vp)

    def _handle_api(self, path, method, session):
        route = path[len("/__api__/"):].strip("/")

        # 无鉴权
        if route == "login" and method == "POST":
            return self._api_login()
        if route == "setup" and method == "POST":
            return self._api_setup()
        if route == "logout" and method == "POST":
            return self._api_logout()

        # 只读接口在“允许访客”时不需要登录
        if method == "POST" and route in ("search", "search-name") \
                and not self._session() and not getattr(
                    self.cfg, "require_login", True):
            session = self._guest()
            if route == "search":
                return self._api_search()
            return self._api_search_name()

        # 需要鉴权
        session = self._require_auth()

        if route == "device-name" and method == "POST":
            return self._api_device_name(session)
        if route == "password" and method == "POST":
            return self._api_change_password(session)

        if route == "file-meta" and method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            fp = (q.get("path") or [""])[0].strip()
            return self._send_json(200, self.filemeta.get(fp))

        if route == "trash" and method == "GET":
            if self.trash:
                self.trash.auto_purge()
            items = self._trash_mine(session)
            return self._send_json(200, {
                "items": items,
                "stats": {
                    "count": len(items),
                    "bytes": sum(int(i.get("size") or 0) for i in items),
                },
                "owner": session["username"] if session["role"] != "admin" else "",
                "admin": session["role"] == "admin",
            })
        if route == "trash/restore" and method == "POST":
            item_id = (self._read_json().get("id") or "").strip()
            item = self._trash_owned(session, item_id)
            try:
                target = self.trash.restore(item_id, self.mounts)
            except ValueError as e:
                raise ApiError(400, str(e))
            self.audit.write(self._client_ip(), "trash_restore", item.get("vpath", ""),
                             user=session["username"])
            return self._send_json(200, {"ok": True, "path": self._vpath(target)})
        if route == "trash/purge" and method == "POST":
            item_id = (self._read_json().get("id") or "").strip()
            self._trash_owned(session, item_id)
            self.trash.delete(item_id)
            self.audit.write(self._client_ip(), "trash_delete", item_id,
                             user=session["username"])
            return self._send_json(200, {"ok": True})
        if route == "trash/empty" and method == "POST":
            items = self._trash_mine(session)
            for it in items:
                self.trash.delete(it["id"])
            self.audit.write(self._client_ip(), "trash_empty", str(len(items)),
                             user=session["username"])
            return self._send_json(200, {"ok": True, "count": len(items)})
        if route == "nearby" and method == "GET":
            import time as _time
            now = _time.time()
            if getattr(self, "_nearby_cache", None) and \
                    now - getattr(self, "_nearby_ts", 0) < 10:
                peers = self._nearby_cache
            else:
                try:
                    peers = discovery.discover(3.0)
                except Exception:
                    peers = []
                self._nearby_cache = peers
                self._nearby_ts = now
            me = self._server_device()
            for p in peers:
                p["self"] = bool(p.get("name") == me and
                                 int(p.get("port") or 0) == int(self.cfg.port))
            self.nearby.remember(peers)
            online = {str(p.get("url") or "") for p in peers if not p.get("self")}
            recent = self.nearby.recent(exclude=online)
            return self._send_json(200, {"peers": peers, "recent": recent,
                                         "device": me,
                                         "enabled": bool(
                                             getattr(self.cfg, "discovery_enabled", True))})
        if route == "nearby/add" and method == "POST":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可添加设备")
            b = self._read_json()
            raw = str(b.get("url") or "").strip()
            if not raw:
                raise ApiError(400, "请输入设备地址")
            if "://" not in raw:
                raw = "http://" + raw
            try:
                u = urllib.parse.urlsplit(raw)
                scheme = (u.scheme or "http").lower()
                host = u.hostname
                port = u.port or (443 if scheme == "https" else 8765)
            except ValueError as e:
                raise ApiError(400, f"设备地址无效：{e}")
            if scheme not in ("http", "https") or not host:
                raise ApiError(400, "设备地址必须是 http(s)://主机:端口")
            if not (1 <= port <= 65535):
                raise ApiError(400, "端口无效")
            url = f"{scheme}://{host}:{port}/"
            name = str(b.get("name") or "").strip() or host
            self.nearby.remember([{"name": name, "host": host, "port": port,
                                   "url": url, "version": "", "manual": True}])
            self.audit.write(self._client_ip(), "nearby_add", url,
                             user=session["username"])
            return self._send_json(200, {"ok": True, "url": url, "name": name})
        if route == "nearby/recent" and method == "DELETE":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可清除设备记录")
            self.nearby.clear()
            return self._send_json(200, {"ok": True})
        if route == "alerts" and method == "GET":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可查看告警")
            pending = 0
            try:
                pending = len([d for d in self.users_db.list_devices()
                               if d.get("status") == "pending"])
            except Exception:
                pass
            return self._send_json(200, {
                "alerts": admin_report._warnings(self),
                "pending_devices": pending,
            })
        if route == "requests" and method == "GET":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可管理请求箱")
            return self._send_json(200, {"requests": self.file_requests.list()})
        if route == "requests/create" and method == "POST":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可管理请求箱")
            b = self._read_json()
            vpath = "/" + str(b.get("path") or "").strip("/")
            mount = self.mounts.mount_of(vpath)
            if mount is None or mount.readonly or mount.drop:
                raise ApiError(400, "请选择一个可写共享目录")
            try:
                local = self._resolve(vpath + "/")
            except ApiError:
                raise ApiError(400, "目录不存在")
            if not os.path.isdir(local):
                raise ApiError(400, "目录不存在")
            try:
                ttl = int(b.get("ttl_hours") or 24)
            except (TypeError, ValueError):
                ttl = 24
            try:
                max_mb = int(b.get("max_mb") or 2048)
            except (TypeError, ValueError):
                max_mb = 2048
            ttl = max(0, min(ttl, 24 * 365))
            max_mb = max(1, min(max_mb, 8192))
            title = str(b.get("title") or "").strip()[:80]
            info = self.file_requests.create(vpath, title, ttl, max_mb)
            self.audit.write(self._client_ip(), "request_create", vpath,
                             user=session["username"])
            return self._send_json(200, {"ok": True, "request": info})
        if route.startswith("requests/") and method == "DELETE":
            if session["role"] != "admin":
                raise ApiError(403, "仅管理员可管理请求箱")
            token = route[len("requests/"):].strip("/")
            ok = self.file_requests.delete(token)
            if not ok:
                raise ApiError(404, "请求链接不存在")
            self.audit.write(self._client_ip(), "request_delete", token[:8],
                             user=session["username"])
            return self._send_json(200, {"ok": True})
        if route == "shares" and method == "GET":
            owner = None if session["role"] == "admin" else session["username"]
            return self._send_json(200, {
                "shares": self.shares.list(owner=owner),
                "base_url": self._public_base_url(),
            })
        if route == "shares/password" and method == "POST":
            return self._api_share_password(session)
        if route.startswith("shares/") and method == "DELETE":
            token = route[len("shares/"):].strip("/")
            info = self.shares.get(token)
            if not info:
                raise ApiError(404, "分享不存在或已过期")
            if session["role"] != "admin" and info.get("owner") != session["username"]:
                raise ApiError(403, "只能删除自己创建的分享")
            self.shares.delete(token)
            self.audit.write(self._client_ip(), "share_delete",
                             info.get("path", ""), user=session["username"])
            return self._send_json(200, {"ok": True})

        # admin 相关
        if route.startswith("admin/"):
            if session["role"] != "admin":
                raise ApiError(403, "需要管理员权限")
            sub = route[len("admin/"):]
            if sub.startswith("2fa/"):
                return self._api_2fa(sub[len("2fa/"):], method, session)
            if method == "GET":
                if sub == "users":
                    return self._send_json(200, {"users": self.users_db.list_users()})
                if sub == "shares":
                    return self._send_json(200, {"shares": self.shares.list()})
                if sub == "audit/verify":
                    return self._send_json(200, self.audit.verify())
                if sub == "audit/export":
                    return self._serve_audit_csv()
                if sub == "audit":
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    try:
                        limit = max(1, min(int((q.get("limit") or ["100"])[0]), 500))
                    except ValueError:
                        limit = 100
                    try:
                        offset = max(0, min(int((q.get("offset") or ["0"])[0]), 100000))
                    except ValueError:
                        offset = 0
                    kind = (q.get("kind") or [""])[0]
                    return self._serve_audit(limit, offset, kind)
                if sub.startswith("stats"):
                    q = urllib.parse.parse_qs(
                        urllib.parse.urlparse(self.path).query)
                    try:
                        days = int((q.get("days") or ["7"])[0])
                    except ValueError:
                        days = 7
                    return self._send_json(200, self.audit.stats(days))
                if sub == "backup":
                    return self._serve_backup()
                if sub == "info":
                    return self._send_json(
                        200, admin_report.info_payload(self, cache_stats))

                if sub == "devices":
                    return self._send_json(
                        200, {"devices": self.users_db.list_devices()})
                if sub == "sessions":
                    current = hashlib.sha256(
                        (self._get_token() or "").encode()).hexdigest()
                    items = self.users_db.list_sessions()
                    for it in items:
                        it["current"] = (it["token_hash"] == current)
                        it["token_hash"] = it["token_hash"][:16]
                    return self._send_json(200, {"sessions": items})
                if sub == "webdav/locks":
                    now = time.time()
                    items = []
                    with self._dav_lock_mu:
                        for tok, (locked, exp) in list(self._dav_locks.items()):
                            if exp <= now:
                                self._dav_locks.pop(tok, None)
                                continue
                            items.append({
                                "token": tok[-8:],
                                "path": locked,
                                "expires": int(exp),
                                "remaining": max(0, int(exp - now)),
                            })
                    return self._send_json(200, {"locks": items})
                if sub == "trash":
                    if self.trash:
                        self.trash.auto_purge()
                    return self._send_json(200, {
                        "items": self.trash.list() if self.trash else [],
                        "stats": self.trash.stats() if self.trash else {},
                    })
            if method == "POST":
                mdev = re.match(r"^devices/(\d+)$", sub)
                if mdev:
                    body = self._read_json()
                    action = (body.get("action") or "").strip()
                    status = {"approve": "approved", "reject": "rejected"}.get(action)
                    if not status:
                        raise ApiError(400, "未知操作")
                    if not self.users_db.set_device_status(int(mdev.group(1)), status):
                        raise ApiError(404, "设备不存在")
                    self.audit.write(self._client_ip(), "device_" + action,
                                     mdev.group(1), user=session["username"])
                    return self._send_json(200, {"ok": True})
                if sub == "users":
                    body = self._read_json()
                    try:
                        self.users_db.create_user(
                            body.get("username", "").strip(),
                            body.get("password", ""),
                            body.get("role", "viewer"))
                        self.audit.write(self._client_ip(), "add_user",
                                         body.get("username", ""),
                                         user=session["username"])
                        return self._send_json(200, {"ok": True})
                    except ValueError as e:
                        raise ApiError(400, str(e))
                if re.match(r"^users/\d+/quota$", sub):
                    uid = int(sub.split("/")[1])
                    body = self._read_json()
                    try:
                        mb = int(body.get("quota_mb") or 0)
                    except (TypeError, ValueError):
                        raise ApiError(400, "配额必须是数字")
                    if mb < 0:
                        raise ApiError(400, "配额不能为负数")
                    self.users_db.set_quota(uid, mb)
                    self.audit.write(self._client_ip(), "set_quota", str(uid),
                                     f"{mb} MB", user=session["username"])
                    return self._send_json(200, {"ok": True, "quota_mb": mb})
                if re.match(r"^users/\d+/role$", sub):
                    uid = int(sub.split("/")[1])
                    body = self._read_json()
                    new_role = body.get("role", "viewer")
                    if uid == int(session["id"]) and new_role != "admin":
                        raise ApiError(400, "不能修改自己的管理员角色")
                    if self.users_db.is_last_admin(uid) and new_role != "admin":
                        raise ApiError(400, "不能降级最后一个管理员")
                    try:
                        self.users_db.update_role(uid, new_role)
                        self.users_db.revoke_user_sessions(uid)
                        self.audit.write(self._client_ip(), "set_role", str(uid),
                                         new_role, user=session["username"])
                        return self._send_json(200, {"ok": True})
                    except ValueError as e:
                        raise ApiError(400, str(e))
                if sub == "clean-cache":
                    body = self._read_json()
                    older = self._as_int(body.get("older_than", 0))
                    freed = clean_cache(older_than=older)
                    self.audit.write(self._client_ip(), "clean_cache",
                                     f"{freed} bytes",
                                     user=session["username"])
                    return self._send_json(200, {"ok": True,
                                                 "freed": freed,
                                                 "stats": cache_stats()})
                if sub == "cache-stats":
                    return self._send_json(200, cache_stats())
                if re.match(r"^users/\d+/name$", sub):
                    uid = int(sub.split("/")[1])
                    body = self._read_json()
                    try:
                        self.users_db.rename_user(uid, body.get("name") or "")
                    except ValueError as e:
                        raise ApiError(400, str(e))
                    self.audit.write(self._client_ip(), "rename_user", str(uid),
                                     user=session["username"])
                    return self._send_json(200, {"ok": True})
                if re.match(r"^users/\d+/password$", sub):
                    uid = int(sub.split("/")[1])
                    body = self._read_json()
                    try:
                        self.users_db.change_password(uid, body.get("password") or "")
                        self.users_db.revoke_user_sessions(uid)
                    except ValueError as e:
                        raise ApiError(400, str(e))
                    self.audit.write(self._client_ip(), "reset_password", str(uid),
                                     user=session["username"])
                    return self._send_json(200, {"ok": True})
            if method == "POST":
                if sub == "trash/restore":
                    body = self._read_json()
                    item_id = str(body.get("id") or "")
                    try:
                        target = self.trash.restore(item_id, self.mounts)
                    except (ValueError, OSError) as e:
                        raise ApiError(400, str(e))
                    self.audit.write(self._client_ip(), "trash_restore",
                                     self._vpath(target), user=session["username"])
                    return self._send_json(200, {"ok": True,
                                                 "path": self._vpath(target)})
                if sub == "webdav/unlock":
                    body = self._read_json()
                    tok = (body.get("token") or "").strip()
                    removed = 0
                    with self._dav_lock_mu:
                        for key in list(self._dav_locks):
                            if key.endswith(tok) or key == tok:
                                self._dav_locks.pop(key, None)
                                removed += 1
                    self.audit.write(self._client_ip(), "dav_unlock", tok,
                                     "ok" if removed else "miss",
                                     user=session.get("username", ""))
                    return self._send_json(200, {"removed": removed})
                if sub == "sessions/revoke-all":
                    keep = self._session_hash()
                    n = self.users_db.revoke_other_sessions(int(session["id"]), keep)
                    self.audit.write(self._client_ip(), "revoke_sessions", str(n),
                                     user=session["username"])
                    return self._send_json(200, {"ok": True, "removed": n})
                if sub == "trash/empty":
                    n = self.trash.empty() if self.trash else 0
                    self.audit.write(self._client_ip(), "trash_empty", str(n),
                                     user=session["username"])
                    return self._send_json(200, {"ok": True, "removed": n})
            if method == "DELETE":
                if re.match(r"^users/\d+$", sub):
                    uid = int(sub.split("/")[1])
                    if uid == session["id"]:
                        raise ApiError(400, "不能删除自己")
                    if self.users_db.is_last_admin(uid):
                        raise ApiError(400, "不能删除最后一个管理员")
                    self.users_db.delete_user(uid)
                    self.audit.write(self._client_ip(), "delete_user", str(uid),
                                     user=session["username"])
                    return self._send_json(200, {"ok": True})
                if re.match(r"^shares/[A-Za-z0-9_-]+$", sub):
                    token = sub.split("/")[1]
                    self.shares.delete(token)
                    return self._send_json(200, {"ok": True})
                if re.match(r"^sessions/[0-9a-f]{16}$", sub):
                    prefix = sub.split("/")[1]
                    hit = [x for x in self.users_db.list_sessions()
                           if x["token_hash"].startswith(prefix)]
                    ok = bool(hit) and self.users_db.revoke_session_hash(
                        hit[0]["token_hash"])
                    self.audit.write(self._client_ip(), "revoke_session",
                                     prefix, result="ok" if ok else "missing",
                                     user=session["username"])
                    return self._send_json(200 if ok else 404, {"ok": ok})
                if re.match(r"^trash/[0-9a-f]+$", sub):
                    item_id = sub.split("/")[1]
                    ok = self.trash.delete(item_id) if self.trash else False
                    self.audit.write(self._client_ip(), "trash_delete", item_id,
                                     result="ok" if ok else "missing",
                                     user=session["username"])
                    return self._send_json(200 if ok else 404, {"ok": ok})
            raise ApiError(404, "未知 admin 接口")

        if method != "POST":
            raise ApiError(405, "仅支持 POST")

        if route == "file-meta":
            return self._api_file_meta(session)
        if route == "rename":
            return self._api_rename(session)
        if route == "delete":
            return self._api_delete(session)
        if route == "batch-delete":
            return self._api_batch_delete(session)
        if route == "batch-zip":
            return self._api_batch_zip(session)
        if route == "mkdir":
            return self._api_mkdir(session)
        if route == "mkdirs":
            return self._api_mkdirs(session)
        if route == "instant-upload":
            return self._api_instant_upload(session)
        if route == "unzip":
            return self._api_unzip(session)
        if route == "init-upload":
            return self._api_init_upload()
        if route == "upload-status":
            return self._api_upload_status()
        if route == "chunk":
            return self._api_chunk()
        if route == "complete-upload":
            return self._api_complete_upload(session)
        if route == "abort-upload":
            return self._api_abort_upload()
        if route == "search":
            return self._api_search()
        if route == "search-name":
            return self._api_search_name()
        if route == "move":
            return self._api_move(session, copy=False)
        if route == "copy":
            return self._api_move(session, copy=True)
        if route == "share-create":
            return self._api_share_create(session)
        if route == "password":
            return self._api_change_password(session)
        raise ApiError(404, "未知接口")

    FILE_ACTIONS = {
        "upload", "upload_instant", "delete", "rename", "mkdir", "move",
        "copy", "unzip", "dav_put", "dav_mkcol", "dav_delete", "dav_move",
        "dav_copy", "trash_restore", "trash_delete", "trash_empty",
    }

    def _serve_audit(self, limit, offset=0, kind=""):
        entries = []
        if kind == "file":
            lines = self.audit.read_lines(1000000)
        else:
            lines = self.audit.read_lines(limit + offset)
        for line in lines:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        if kind == "file":
            entries = [e for e in entries if e.get("action") in self.FILE_ACTIONS]
        entries.reverse()  # 最新在上
        total = len(entries) if kind == "file" else self.audit.count()
        page = entries[offset:offset + limit]
        self._send_json(200, {"entries": page, "total": total,
                              "offset": offset})

    def _serve_backup(self):
        """打包配置/账号/分享/审计，下载成 zip（账号库用 SQLite 在线备份）。"""
        import sqlite3
        import tempfile
        from config import CONFIG_FILE

        buf = io.BytesIO()
        tmp_db = ""
        try:
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                if os.path.isfile(CONFIG_FILE):
                    z.write(CONFIG_FILE, "server_config.json")
                if os.path.isfile(getattr(self.shares, "path", "")):
                    z.write(self.shares.path, "shares.json")
                ap = getattr(self.audit, "path", "")
                if ap and os.path.isfile(ap):
                    z.write(ap, "audit.jsonl")
                if os.path.isfile(self.users_db.path):
                    fd, tmp_db = tempfile.mkstemp(suffix=".db")
                    os.close(fd)
                    src = sqlite3.connect(
                        f"file:{self.users_db.path}?mode=ro", uri=True)
                    dst = sqlite3.connect(tmp_db)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                        src.close()
                    z.write(tmp_db, "users.db")
        finally:
            if tmp_db:
                try:
                    os.remove(tmp_db)
                except OSError:
                    pass
        data = buf.getvalue()
        name = "LanShare-backup-" + datetime.now().strftime("%Y%m%d-%H%M") + ".zip"
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.audit.write(self._client_ip(), "backup", name)

    def _serve_audit_csv(self):
        data = self.audit.export_csv().encode("utf-8-sig")
        signature = self.audit.sign_export(data)
        name = "lanshare-audit-" + datetime.now().strftime("%Y%m%d-%H%M") + ".csv"
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition",
                         f"attachment; filename*=UTF-8''{urllib.parse.quote(name)}")
        self.send_header("X-LanShare-Signature", signature or "unsigned")
        self.send_header("X-LanShare-Signature-Algorithm", "HMAC-SHA256")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _api_device_name(self, session):
        body = self._read_json()
        name = (body.get("name") or "").strip()
        if not name or len(name) > 32:
            raise ApiError(400, "设备名称需为 1-32 个字符")
        token_hash = self._session_hash()
        self.users_db.set_session_device(token_hash, name)
        self.audit.write(self._client_ip(), "device_name", name,
                         user=session.get("username", ""))
        self._publish(action="device", name=name, user=session.get("username"))
        return self._send_json(200, {"ok": True, "device": name})

    def _api_login(self):
        ip = self._client_ip()
        if self.throttle.is_locked(ip):
            return self._send_json(429, {
                "error": f"尝试过多，请 {self.throttle.lock_remaining(ip)} 秒后再试"})
        body = self._read_json()
        username = (body.get("username") or "").strip()
        password = body.get("password") or ""
        remember = bool(body.get("remember"))
        device = (body.get("device") or "").strip()[:64]
        if not username or not password:
            self.throttle.failure(ip)
            raise ApiError(400, "请填写用户名和密码")
        user = self.users_db.verify(username, password)
        if not user and getattr(self.cfg, "ldap_enabled", False):
            info, ldap_err = ldap_auth.authenticate(
                username, password, ldap_auth.load_config(self.cfg))
            if info:
                user = self.users_db.get_by_username(username)
                if not user:
                    try:
                        self.users_db.create_user(
                            username, secrets.token_urlsafe(32), "viewer")
                    except ValueError:
                        pass
                    user = self.users_db.get_by_username(username)
                if user:
                    self.audit.write(ip, "login_ldap", result="ok",
                                     user=username)
            else:
                self.audit.write(ip, "login_ldap_fail", result="fail",
                                 user=username)
        if not user:
            self.throttle.failure(ip)
            self.metrics.inc("login_failures")
            self.audit.write(ip, "login", result="fail", user=username)
            raise ApiError(401, "用户名或密码错误")
        code = (body.get("code") or "").strip()
        if user.get("totp_enabled"):
            if not code:
                self.throttle.failure(ip)
                raise ApiError(401, "需要两步验证码")
            if not totp.verify(user.get("totp_secret") or "", code):
                self.throttle.failure(ip)
                self.audit.write(ip, "login_2fa_fail", result="fail",
                                 user=username)
                raise ApiError(401, "两步验证码错误")
        self.throttle.success(ip)
        if getattr(self.cfg, "device_approval", False) and user["role"] != "admin":
            key = (body.get("device_key") or "").strip()[:128]
            if not key:
                raise ApiError(403, "设备标识缺失，请刷新页面后重试")
            rec = self.users_db.device_status(user["id"], key)
            if rec is None:
                self.users_db.register_device(user["id"], key, device)
                self.audit.write(ip, "device_pending", device, user=username)
                raise ApiError(403, "设备已提交，等待管理员批准后再登录")
            if rec["status"] != "approved":
                raise ApiError(403, "这台设备尚未获批，请联系管理员")
        ttl = self.cfg.remember_ttl_days * 86400 if remember \
            else self.cfg.session_ttl_minutes * 60
        token = self.users_db.create_session(user["id"], ttl,
                                             ip=self._client_ip(),
                                             device=device)
        self.audit.write(ip, "login", result="ok", user=username)
        max_age = f"; Max-Age={ttl}" if remember else ""
        self._send_json(200, {"ok": True},
                        extra_headers={
                            "Set-Cookie":
                                f"ls_token={token}; Path=/; HttpOnly; SameSite=Lax"
                                + self._cookie_secure() + max_age
                        })

    def _api_2fa(self, action: str, method: str, session: dict):
        """Self-service TOTP setup for the logged-in admin."""
        uid = session["id"]
        username = session["username"]
        state = self.users_db.totp_state(uid) or {}
        if action == "state":
            return self._send_json(200, {"enabled": bool(state.get("enabled"))})
        if method != "POST":
            raise ApiError(405, "方法不允许")
        body = self._read_json()
        if action == "setup":
            if state.get("enabled"):
                raise ApiError(400, "两步验证已启用")
            secret = totp.generate_secret()
            self.users_db.set_totp(uid, secret, False)
            uri = totp.provisioning_uri(secret, username)
            return self._send_json(200, {
                "ok": True, "secret": secret, "uri": uri})
        code = (body.get("code") or "").strip()
        secret = state.get("secret") or ""
        if not secret or not totp.verify(secret, code):
            raise ApiError(400, "验证码错误或已过期")
        if action == "enable":
            self.users_db.set_totp(uid, secret, True)
            self.audit.write(self._client_ip(), "2fa_enable",
                             user=username)
            return self._send_json(200, {"ok": True, "enabled": True})
        if action == "disable":
            self.users_db.set_totp(uid, "", False)
            self.audit.write(self._client_ip(), "2fa_disable",
                             user=username)
            return self._send_json(200, {"ok": True, "enabled": False})
        raise ApiError(404, "未知操作")

    def _api_setup(self):
        if self.users_db.has_users():
            raise ApiError(403, "已初始化")
        body = self._read_json()
        username = (body.get("username") or "").strip()
        password = body.get("password") or ""
        if not username or len(password) < 6:
            raise ApiError(400, "用户名不能为空，密码至少 6 位")
        try:
            self.users_db.create_user(username, password, "admin")
        except ValueError as e:
            raise ApiError(400, str(e))
        user = self.users_db.verify(username, password)
        token = self.users_db.create_session(user["id"], 7 * 86400,
                                             ip=self._client_ip())
        self.audit.write(self._client_ip(), "setup", user=username)
        self._send_json(200, {"ok": True, "token": token},
                        extra_headers={
                            "Set-Cookie":
                                f"ls_token={token}; Path=/; HttpOnly; SameSite=Lax"
                                + self._cookie_secure()
                        })

    def _api_logout(self):
        token = self._get_token()
        if token:
            self.users_db.revoke_session(token)
        self._send_json(200, {"ok": True, "redirect": "/login?logout=1"},
                        extra_headers={
                            "Set-Cookie": COOKIE_CLEAR,
                            "Cache-Control": "no-store",
                        })

    def _check_writable_session(self, session):
        if self.cfg.readonly:
            raise ApiError(403, "只读模式")
        if session["role"] not in ("admin", "editor"):
            raise ApiError(403, "无写入权限（只读账号）")

    def _api_change_password(self, session):
        body = self._read_json()
        old = body.get("old") or ""
        new = body.get("new") or ""
        if not self.users_db.verify(session.get("username") or "", old):
            raise ApiError(400, "当前密码不正确")
        if len(new) < 6:
            raise ApiError(400, "新密码至少 6 位")
        if old == new:
            raise ApiError(400, "新密码不能和当前密码相同")
        self.users_db.change_password(int(session["id"]), new)
        removed = self.users_db.revoke_other_sessions(
            int(session["id"]), self._session_hash())
        self.audit.write(self._client_ip(), "change_password",
                         session.get("username") or "",
                         f"revoked={removed}")
        self._send_json(200, {"ok": True, "removed": removed})

    def _api_file_meta(self, session):
        self._check_writable_session(session)
        body = self._read_json()
        path = (body.get("path") or "").strip()
        if not path:
            raise ApiError(400, "路径不能为空")
        self._require_writable(path)
        if not os.path.exists(self._resolve(path)):
            raise ApiError(404, "目标不存在")
        tags = body.get("tags")
        note = body.get("note")
        try:
            meta = self.filemeta.set(path, tags=tags, note=note)
        except ValueError as e:
            raise ApiError(400, str(e))
        self.audit.write(self._client_ip(), "file_meta", path,
                         user=session["username"])
        self._send_json(200, meta)

    def _api_rename(self, session):
        self._check_writable_session(session)
        body = self._read_json()
        old, new = (body.get("old") or "").strip(), (body.get("new") or "").strip()
        if not old or not new:
            raise ApiError(400, "old / new 不能为空")
        if "/" in new or "\\" in new or new in (".", ".."):
            raise ApiError(400, "非法文件名")
        reason = invalid_filename_reason(new)
        if reason:
            raise ApiError(400, reason)
        src = self._resolve(old)
        self._require_writable(old)
        if not os.path.exists(src):
            raise ApiError(404, "源不存在")
        dst = os.path.join(os.path.dirname(src), new)
        if safe_path(os.path.dirname(src), new) is None:
            raise ApiError(403, "禁止访问")
        if os.path.exists(dst):
            raise ApiError(409, "目标已存在")
        os.rename(src, dst)
        try:
            self.filemeta.move(old, self._vpath(dst))
        except Exception:
            pass
        self.audit.write(self._client_ip(), "rename",
                         f"{old} -> {self._vpath(dst)}",
                         user=session["username"])
        self._publish(action="rename", name=new, path=self._vpath(dst),
                      user=session["username"])
        self._send_json(200, {"ok": True})

    def _api_delete(self, session):
        self._check_writable_session(session)
        target = (self._read_json().get("path") or "").strip()
        if not target:
            raise ApiError(400, "路径不能为空")
        item = self._delete_path(target, session)
        self._send_json(200, {"ok": True, "trash_id": item.get("id")})

    def _trash_mine(self, session):
        items = self.trash.list() if self.trash else []
        if session["role"] != "admin":
            items = [i for i in items
                     if i.get("deleted_by") == session["username"]]
        return items

    def _trash_owned(self, session, item_id):
        if not item_id:
            raise ApiError(400, "缺少回收站条目")
        item = self.trash.get(item_id) if self.trash else None
        if not item:
            raise ApiError(404, "回收站里没有这一项")
        if session["role"] != "admin" and \
                item.get("deleted_by") != session["username"]:
            raise ApiError(403, "只能操作自己删除的文件")
        return item

    def _delete_path(self, target, session):
        self._require_writable(target)
        full = self._resolve(target)
        if not os.path.exists(full):
            raise ApiError(404, "目标不存在")
        for mount in self.mounts.all():
            if mount.path and os.path.normcase(os.path.realpath(full)) == \
                    os.path.normcase(os.path.realpath(mount.path)):
                raise ApiError(403, "不能删除共享根目录")
        try:
            item = self.trash.move_in(full, target, session["username"],
                                      self._client_ip(),
                                      session.get("device", ""))
        except OSError as e:
            raise ApiError(500, f"移入回收站失败: {e}")
        try:
            self.users_db.drop_path(target)
        except Exception:
            pass
        try:
            self.filemeta.drop(target)
        except Exception:
            pass
        self.audit.write(self._client_ip(), "delete", target,
                         user=session["username"], trash_id=item["id"])
        self._publish(action="delete", name=os.path.basename(target),
                      path=target, user=session["username"])
        return item

    def _api_batch_delete(self, session):
        self._check_writable_session(session)
        paths = (self._read_json().get("paths") or [])
        if not isinstance(paths, list) or not paths:
            raise ApiError(400, "paths 不能为空")
        if len(paths) > 500:
            raise ApiError(400, "一次最多删除 500 项")
        errors = []
        for p in paths:
            try:
                self._delete_path(str(p), session)
            except ApiError as e:
                errors.append({"path": p, "error": e.message})
            except Exception as e:
                errors.append({"path": p, "error": str(e)})
        self._send_json(200 if not errors else 207,
                        {"ok": not errors, "errors": errors,
                         "deleted": len(paths) - len(errors)})

    def _api_batch_zip(self, session):
        paths = (self._read_json().get("paths") or [])
        if not isinstance(paths, list) or not paths:
            raise ApiError(400, "paths 不能为空")
        if len(paths) > 200:
            raise ApiError(400, "一次最多打包 200 项")
        token = secrets.token_hex(16)
        out = os.path.join(ZIP_TMP, token + ".zip")
        name = "lan_share_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".zip"
        try:
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
                for p in paths:
                    full = self._resolve(str(p))
                    if not os.path.exists(full):
                        continue
                    if os.path.isfile(full):
                        zf.write(full, os.path.basename(full))
                    else:
                        base_parent = os.path.dirname(full)
                        for root, _, files in os.walk(full):
                            for fn in files:
                                f = os.path.join(root, fn)
                                arc = os.path.relpath(f, base_parent)
                                zf.write(f, arc)
        except Exception as e:
            try:
                os.remove(out)
            except OSError:
                pass
            raise ApiError(500, f"打包失败: {e}")
        try:
            with open(out + ".name", "w", encoding="utf-8") as f:
                f.write(name)
        except OSError:
            pass
        size = os.path.getsize(out)
        self.audit.write(self._client_ip(), "download_zip",
                         f"batch({len(paths)})", size=size,
                         user=session["username"])
        self._send_json(200, {"token": token, "name": name, "size": size})

    def _api_mkdir(self, session):
        self._check_writable_session(session)
        body = self._read_json()
        name = (body.get("name") or "").strip()
        parent = (body.get("parent") or "").strip()
        if not name or "/" in name or "\\" in name or name in (".", ".."):
            raise ApiError(400, "非法文件夹名")
        name_reason = invalid_filename_reason(name)
        if name_reason:
            raise ApiError(400, name_reason)
        parent_path = self._resolve(parent)
        self._require_writable(parent)
        target = os.path.join(parent_path, name)
        if safe_path(parent_path, name) is None:
            raise ApiError(403, "禁止访问")
        if os.path.exists(target):
            raise ApiError(409, "同名已存在")
        os.makedirs(target)
        self.audit.write(self._client_ip(), "mkdir", self._vpath(target),
                         user=session["username"])
        self._publish(action="mkdir", name=name, path=self._vpath(target),
                      user=session["username"])
        self._send_json(200, {"ok": True})

    def _api_mkdirs(self, session):
        """一次创建多级目录（上传文件夹前预建层级）。"""
        self._check_writable_session(session)
        body = self._read_json()
        raw = str(body.get("path", "") or "")
        bad = invalid_relative_reason(raw)
        if bad:
            raise ApiError(400, bad)
        rel = sanitize_relative_path(raw)
        if not rel:
            raise ApiError(400, "路径为空")
        self._require_writable(rel)
        full = self._resolve(rel)
        try:
            os.makedirs(full, exist_ok=True)
        except OSError as e:
            raise ApiError(500, f"创建目录失败: {e}")
        self.audit.write(self._client_ip(), "mkdir", self._vpath(full),
                         user=session["username"])
        self._send_json(200, {"ok": True, "path": self._vpath(full)})

    def _api_instant_upload(self, session):
        """小文件先探测哈希：命中已有内容就直接复制，不再传文件本体。"""
        self._check_writable_session(session)
        body = self._read_json()
        name_raw = str(body.get("name", "") or "")
        name_reason = invalid_filename_reason(name_raw)
        if name_reason:
            raise ApiError(400, name_reason)
        name = sanitize_filename(name_raw)
        rel_raw = str(body.get("rel") or name)
        bad_rel = invalid_relative_reason(rel_raw)
        if bad_rel:
            raise ApiError(400, bad_rel)
        rel = sanitize_relative_path(rel_raw)
        sha = str(body.get("sha256") or "").strip().lower()
        try:
            size = int(body.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if not name or size <= 0 or len(sha) != 64:
            return self._send_json(200, {"instant": False})
        if not rel:
            return self._send_json(200, {"instant": False})
        hit = upstore.find_hash(UPLOAD_TMP, sha, size)
        if not hit:
            return self._send_json(200, {"instant": False})
        hit_vp = self.mounts.vpath_of_local(hit)
        hit_mount = self.mounts.split(hit_vp)[0] if hit_vp else None
        if not hit_vp or hit_mount is None or hit_mount.mode == "drop":
            return self._send_json(200, {"instant": False})
        self._require_writable(rel)
        dest = self._resolve(rel)
        if not dest:
            return self._send_json(200, {"instant": False})
        dest = self._unique_dest(dest, hit)
        self._quota_check(session, size)
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.abspath(hit) != os.path.abspath(dest):
                shutil.copyfile(hit, dest)
        except OSError as e:
            raise ApiError(500, f"秒传写入失败: {e}")
        self._record_upload_usage(session, self._vpath(dest), size)
        self.metrics.inc("uploads_total")
        self.audit.write(self._client_ip(), "upload_instant",
                         self._vpath(dest), size=size,
                         user=(session.get("username") or "-"))
        self._publish(action="upload", name=os.path.basename(dest),
                      size=size, instant=True,
                      user=(session.get("username") or "-"))
        self._send_json(200, {"instant": True, "name": os.path.basename(dest),
                              "path": self._vpath(dest)})

    def _api_unzip(self, session):
        """解压服务器上的 zip 到指定目录；拒绝穿越路径与超大压缩包。"""
        self._check_writable_session(session)
        body = self._read_json()
        rel = sanitize_relative_path(body.get("path", ""))
        if not rel:
            raise ApiError(400, "压缩包路径为空")
        full = self._resolve(rel)
        if not os.path.isfile(full):
            raise ApiError(404, "压缩包不存在")
        if not zipfile.is_zipfile(full):
            raise ApiError(400, "不是有效的 zip 压缩包")
        dest_rel = sanitize_relative_path(body.get("dest") or os.path.dirname(rel))
        dest = self._resolve(dest_rel)
        self._require_writable(dest_rel)
        os.makedirs(dest, exist_ok=True)
        count = 0
        try:
            with zipfile.ZipFile(full) as zf:
                infos = zf.infolist()
                if len(infos) > 20000:
                    raise ApiError(400, "压缩包内文件过多")
                if sum(max(0, i.file_size) for i in infos) > 8 * 1024 ** 3:
                    raise ApiError(400, "压缩包解压后过大")
                for info in infos:
                    bad = invalid_relative_reason(
                        info.filename.replace("\\", "/"))
                    if bad:
                        raise ApiError(
                            400, f"压缩包内文件名不合法：{info.filename}。{bad}")
                for info in infos:
                    name = info.filename.replace("\\", "/")
                    parts = [p for p in name.split("/") if p not in ("", ".")]
                    if not parts or any(p == ".." or ":" in p for p in parts):
                        continue
                    target = os.path.join(dest, *parts)
                    if os.path.commonpath([dest, target]) != dest:
                        continue
                    if info.is_dir():
                        os.makedirs(target, exist_ok=True)
                        continue
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with zf.open(info) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out, 1024 * 1024)
                    count += 1
        except zipfile.BadZipFile:
            raise ApiError(400, "压缩包已损坏")
        if body.get("remove"):
            try:
                os.remove(full)
            except OSError:
                pass
        self.audit.write(self._client_ip(), "unzip", self._vpath(dest),
                         user=session["username"], size=count)
        self._publish(action="upload", name=f"解压 {count} 个文件",
                      path=self._vpath(dest), user=session["username"])
        self._send_json(200, {"ok": True, "files": count,
                              "path": self._vpath(dest)})

    def _api_share_password(self, session):
        body = self._read_json()
        tokens = body.get("tokens") or []
        if not isinstance(tokens, list) or not tokens:
            raise ApiError(400, "请选择要改密码的分享")
        pwd = str(body.get("password") or "")[:64]
        if len(pwd) == 1:
            raise ApiError(400, "密码至少 2 位，留空表示取消密码")
        done = 0
        for token in tokens[:500]:
            info = self.shares.get(str(token))
            if not info:
                continue
            if session["role"] != "admin" and info.get("owner") != session["username"]:
                continue
            if self.shares.set_password(str(token), pwd):
                done += 1
        self.audit.write(self._client_ip(), "share_password",
                         f"{done} 个分享", user=session["username"])
        return self._send_json(200, {"ok": True, "updated": done})

    def _api_share_create(self, session):
        body = self._read_json()
        path = (body.get("path") or "").strip()
        try:
            ttl = int(body.get("ttl", 86400))
            max_dl = int(body.get("max_downloads", 0) or 0)
            max_views = int(body.get("max_views", 0) or 0)
        except (TypeError, ValueError):
            raise ApiError(400, "ttl / max_downloads / max_views 必须是整数")
        password = str(body.get("password") or "")[:128]
        if not path:
            raise ApiError(400, "路径不能为空")
        if ttl > 0:
            ttl = max(60, min(ttl, 30 * 86400))
        max_dl = max(0, min(max_dl, 100000))
        max_views = max(0, min(max_views, 100000))
        full = self._resolve(path)
        if not os.path.exists(full):
            raise ApiError(404, "路径不存在")
        mount = self.mounts.mount_of(path)
        if mount is not None and mount.drop:
            raise ApiError(400, "投递箱里的内容不能被分享")
        allow = str(body.get("allow") or "any").lower()
        allow_ips = str(body.get("allow_ips") or "").strip()[:512]
        if allow not in ("any", "lan", "ip"):
            allow = "any"
        if allow == "ip":
            for part in re.split(r"[,;\s]+", allow_ips):
                if not part:
                    continue
                try:
                    if "/" in part:
                        ipaddress.ip_network(part, strict=False)
                    else:
                        ipaddress.ip_address(part)
                except ValueError:
                    raise ApiError(400, "allow_ips 里有非法 IP 或网段")
        info = self.shares.create(path, ttl, password, max_dl,
                                  owner=session["username"],
                                  allow=allow, allow_ips=allow_ips,
                                  max_views=max_views)
        self.audit.write(self._client_ip(), "share_create", path,
                         user=session["username"])
        self._send_json(200, {
            "token": info["token"],
            "url": self._public_base_url() + "/__share__/" + info["token"] + "/",
            "share": self.shares._public(info["token"], info),
        })

    # ---------- 分片上传 ----------
    MAX_CHUNK_BYTES = 32 * 1024 * 1024

    def _stage_index(self, uid):
        return upstore.stage_index(UPLOAD_TMP, uid)

    def _upload_dir(self, uid):
        if not uid or not TOKEN_RE.match(uid):
            raise ApiError(400, "非法 upload_id")
        d = upstore.upload_dir(UPLOAD_TMP, uid)
        if not os.path.isdir(d):
            raise ApiError(404, "上传会话不存在")
        return d

    @staticmethod
    def _as_int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    DATAFILE = "data.bin"

    @staticmethod
    def _expected_chunk(size, chunk_size, index, total):
        return upstore.expected_chunk(size, chunk_size, index, total)

    def _valid_parts(self, d, meta):
        return upstore.valid_parts(d, meta)

    def _api_init_upload(self):
        body = self._read_json()
        raw_name = str(body.get("name", "") or "")
        name_reason = invalid_filename_reason(raw_name)
        if name_reason:
            raise ApiError(400, name_reason)
        rel_raw = str(body.get("relative_path", "") or "")
        base_raw = str(body.get("base_path", "") or "")
        for bad in (invalid_relative_reason(base_raw),
                    invalid_relative_reason(rel_raw)):
            if bad:
                raise ApiError(400, bad)
        name = sanitize_filename(raw_name)
        size = self._as_int(body.get("size"))
        total = self._as_int(body.get("total_chunks"))
        chunk_size = self._as_int(body.get("chunk_size"))
        base = sanitize_relative_path(base_raw)
        rel = sanitize_relative_path(rel_raw)
        # base_path 是当前浏览目录；relative_path 是所选文件夹内的路径
        rel = "/".join(p for p in (base, rel) if p)
        if not name or size <= 0 or total <= 0:
            raise ApiError(400, "参数错误")
        if total > 100000:
            raise ApiError(400, "分片数量过大")
        # 老客户端不带 chunk_size：按 size / total 反推，保证续传校验一致
        if chunk_size <= 0:
            chunk_size = max(1, -(-size // total))
        if chunk_size > self.MAX_CHUNK_BYTES:
            chunk_size = self.MAX_CHUNK_BYTES
        if total != -(-size // chunk_size):
            total = -(-size // chunk_size)
        if self.cfg.max_upload_mb and size > self.cfg.max_upload_mb * 1024 * 1024:
            raise ApiError(413, f"文件超过 {self.cfg.max_upload_mb} MB 限制")
        sess = self._session() or {}
        self._quota_check(sess, size)
        file_hash = (body.get("hash") or "").strip().lower()
        if len(file_hash) == 64:
            hit = upstore.find_hash(UPLOAD_TMP, file_hash, size)
            if hit:
                dest = hit
                if rel:
                    try:
                        dest = self._resolve(rel)
                        self._require_writable(rel)
                    except ApiError:
                        raise
                    except OSError:
                        dest = hit
                dest = self._unique_dest(dest, hit)
                if os.path.abspath(dest) != os.path.abspath(hit):
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copyfile(hit, dest)
                vpath = self._vpath(dest)
                self._record_upload_usage(sess, vpath, size)
                self.metrics.inc("uploads_total")
                self.audit.write(self._client_ip(), "upload_instant",
                                 vpath, size=size,
                                 user=(sess.get("username") or "-"))
                self._publish(action="upload", name=os.path.basename(dest),
                              size=size, instant=True)
                self._send_json(200, {"instant": True,
                                      "name": os.path.basename(dest)})
                return
        uid = secrets.token_hex(16)
        # 分片放在目标目录下的隐藏目录里：同盘 -> 合并时 os.replace 级别快，
        # 不会再把整个文件从 C 盘复制一遍；失败则退回程序缓存目录。
        target_dir = ""
        if rel:
            try:
                target_dir = self.mounts.resolve(
                    os.path.dirname(rel)) or ""
            except Exception:
                target_dir = ""
        elif self.mounts.mounts:
            target_dir = self.mounts.mounts[0].path
        d = ""
        if target_dir and os.path.isdir(target_dir):
            try:
                stage_root = os.path.join(target_dir, STAGE_DIRNAME)
                os.makedirs(stage_root, exist_ok=True)
                d = os.path.join(stage_root, uid)
                os.makedirs(d)
            except OSError:
                d = ""
        if not d:
            d = os.path.join(UPLOAD_TMP, uid)
            os.makedirs(d)
        else:
            os.makedirs(os.path.join(UPLOAD_TMP, "index"), exist_ok=True)
            try:
                with open(self._stage_index(uid), "w", encoding="utf-8") as f:
                    f.write(d)
            except OSError:
                pass
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"name": name, "size": size, "total_chunks": total,
                       "chunk_size": chunk_size, "relative_path": rel,
                       "hash": file_hash if len(file_hash) == 64 else "",
                       "created": time.time()}, f)
        self._send_json(200, {"upload_id": uid, "received": []})

    def _api_upload_status(self):
        uid = self._read_json().get("upload_id", "")
        d = self._upload_dir(uid)
        try:
            with open(os.path.join(d, "meta.json"), "r", encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError):
            raise ApiError(400, "上传会话已损坏")
        received = self._valid_parts(d, meta)
        self._send_json(200, {"upload_id": uid, "received": received,
                              "total_chunks": meta.get("total_chunks", 0),
                              "chunk_size": meta.get("chunk_size", 0),
                              "size": meta.get("size", 0)})

    def _api_chunk(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        uid = (q.get("upload_id") or [""])[0]
        try:
            index = int((q.get("index") or ["0"])[0])
        except ValueError:
            raise ApiError(400, "非法 index")
        if index < 0 or index > 99999:
            raise ApiError(400, "非法 index")
        d = self._upload_dir(uid)
        try:
            with open(os.path.join(d, "meta.json"), "r", encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError):
            raise ApiError(400, "上传会话已损坏")
        if index >= int(meta.get("total_chunks") or 0):
            raise ApiError(400, "分片序号超出范围")
        n = self._content_length()
        if n <= 0:
            raise ApiError(400, "缺少分片数据")
        if n > self.MAX_CHUNK_BYTES:
            self.close_connection = True
            raise ApiError(413, "分片过大")
        size_meta = self._as_int(meta.get("size"))
        chunk_size = self._as_int(meta.get("chunk_size")) or 5 * 1024 * 1024
        total = self._as_int(meta.get("total_chunks"))
        want = self._expected_chunk(size_meta, chunk_size, index, total)
        if want > 0 and n != want:
            self.close_connection = True
            raise ApiError(400, f"分片大小不对: {n}/{want}")
        path = os.path.join(d, f"{index:08d}.part")
        # 分片累计大小校验：防止初始化时伪造 size 绕过单文件上限。
        try:
            used = sum(os.path.getsize(os.path.join(d, name))
                       for name in os.listdir(d)
                       if name.endswith(".part") and
                       name != os.path.basename(path))
        except OSError:
            used = 0
        limit_bytes = max(0, int(getattr(self.cfg, "max_upload_mb", 0) or 0)) * 1024 * 1024
        if limit_bytes and used + n > limit_bytes:
            self.close_connection = True
            raise ApiError(413, f"文件超过上限 {self.cfg.max_upload_mb} MB")
        tmp = path + ".tmp"
        read = 0
        try:
            with open(tmp, "wb") as f:
                while read < n:
                    chunk = self.rfile.read(min(STREAM_CHUNK, n - read))
                    if not chunk:
                        break
                    f.write(chunk)
                    read += len(chunk)
            if read != n:
                raise OSError("short read")
            os.replace(tmp, path)
        except OSError as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            if read != n:
                self.close_connection = True
                raise ApiError(400, "分片数据不完整")
            raise ApiError(500, f"写入分片失败: {e}")
        self.metrics.inc("bytes_received", read)
        self._send_json(200, {"ok": True})

    def _api_complete_upload(self, session):
        self._check_writable_session(session)
        body = self._read_json()
        uid = body.get("upload_id", "")
        expect_hash = (body.get("hash") or "").strip().lower()
        d = self._upload_dir(uid)
        try:
            with open(os.path.join(d, "meta.json"), "r", encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, json.JSONDecodeError):
            raise ApiError(400, "上传会话已损坏")
        bad = (invalid_relative_reason(meta.get("relative_path", "")) or
               invalid_filename_reason(meta.get("name", "")))
        if bad:
            raise ApiError(400, bad)
        total = self._as_int(meta.get("total_chunks"))
        valid = self._valid_parts(d, meta)
        if len(valid) != total:
            missing = [i for i in range(total) if i not in set(valid)]
            raise ApiError(409, "分片不完整，请续传", extra={
                "missing": missing[:500],
                "received": valid,
                "total_chunks": total,
            })
        parts = [f"{i:08d}.part" for i in valid]
        rel = meta["relative_path"]
        target_dir_rel = os.path.dirname(rel) if rel else ""
        mount = self.mounts.mount_of(target_dir_rel or rel)
        if mount is None or mount.readonly:
            raise ApiError(403, "该共享位置不允许上传")
        target_dir = self.mounts.resolve(target_dir_rel)
        if target_dir is None:
            raise ApiError(403, "禁止访问")
        expected = self._as_int(meta.get("size"))
        got = sum(os.path.getsize(os.path.join(d, p)) for p in parts)
        if expected and got != expected:
            raise ApiError(400, f"文件大小不符: {got}/{expected}")
        self._quota_check(session, got)
        os.makedirs(target_dir, exist_ok=True)
        base = sanitize_filename(os.path.basename(rel or meta["name"]))
        dst = os.path.join(target_dir, base)
        stem, ext = os.path.splitext(base)
        n = 1
        while os.path.exists(dst):
            dst = os.path.join(target_dir, f"{stem}_{n}{ext}")
            n += 1
        try:
            with open(dst, "wb") as out:
                for p in parts:
                    with open(os.path.join(d, p), "rb") as src:
                        shutil.copyfileobj(src, out, STREAM_CHUNK * 4)
            sha = ""
            try:
                sha = upstore.hash_file(dst)
                expected = expect_hash or (meta.get("hash") or "").lower()
                if expected and len(expected) == 64 and sha.lower() != expected:
                    try:
                        os.remove(dst)
                    except OSError:
                        pass
                    raise ApiError(400, "文件校验失败，请重试")
                upstore.remember_hash(UPLOAD_TMP, sha, dst,
                                      os.path.getsize(dst))
            except OSError:
                pass
            self.metrics.inc("uploads_total")
            vpath2 = self._vpath(dst)
            self._record_upload_usage(session, vpath2, os.path.getsize(dst))
            self.audit.write(self._client_ip(), "upload", vpath2,
                             size=os.path.getsize(dst), user=session["username"])
            self._publish(action="upload", name=os.path.basename(dst),
                          size=os.path.getsize(dst), instant=False)
            self._notify_upload(os.path.basename(dst), os.path.getsize(dst))
            self._send_json(200, {"ok": True, "name": os.path.basename(dst),
                                  "sha256": sha})
        except OSError as e:
            try:
                if os.path.exists(dst):
                    os.remove(dst)
            except OSError:
                pass
            raise ApiError(500, f"写入文件失败: {e}")
        finally:
            shutil.rmtree(d, ignore_errors=True)
            try:
                os.remove(self._stage_index(uid))
            except OSError:
                pass
            parent = os.path.dirname(d)
            if os.path.basename(parent) == STAGE_DIRNAME:
                try:
                    os.rmdir(parent)
                except OSError:
                    pass

    def _api_abort_upload(self):
        uid = self._read_json().get("upload_id", "")
        if uid and TOKEN_RE.match(uid):
            try:
                d = self._upload_dir(uid)
            except ApiError:
                d = os.path.join(UPLOAD_TMP, uid)
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
                parent = os.path.dirname(d)
                if os.path.basename(parent) == STAGE_DIRNAME:
                    try:
                        os.rmdir(parent)
                    except OSError:
                        pass
            try:
                os.remove(self._stage_index(uid))
            except OSError:
                pass
        self._send_json(200, {"ok": True})

    def _api_move(self, session, copy=False):
        self._check_writable_session(session)
        body = self._read_json()
        paths = body.get("paths") or []
        dest = (body.get("dest") or "").strip()
        if not isinstance(paths, list) or not paths:
            raise ApiError(400, "paths 不能为空")
        if len(paths) > 500:
            raise ApiError(400, "一次最多 500 项")
        dest_local = self._resolve(dest)
        if not os.path.isdir(dest_local):
            raise ApiError(400, "目标不是文件夹")
        self._require_writable(dest)
        errors = []
        done = 0
        for p in paths:
            try:
                src = self._resolve(str(p))
                if not os.path.exists(src):
                    raise ApiError(404, "源不存在")
                self._require_writable(str(p))
                src_real = os.path.realpath(src)
                dest_real = os.path.realpath(dest_local)
                if os.path.normcase(src_real) == os.path.normcase(dest_real):
                    raise ApiError(400, "源和目标相同")
                if os.path.isdir(src) and (
                        os.path.normcase(dest_real).startswith(
                            os.path.normcase(src_real) + os.sep)):
                    raise ApiError(400, "不能移动/复制到自身目录内")
                name = os.path.basename(src.rstrip("/\\")) or "item"
                target = os.path.join(dest_local, name)
                stem, ext = os.path.splitext(target)
                n = 1
                while os.path.exists(target):
                    target = f"{stem}_{n}{ext}"
                    n += 1
                if copy:
                    if os.path.isdir(src):
                        shutil.copytree(src, target)
                    else:
                        shutil.copy2(src, target)
                    try:
                        self.filemeta.set(self._vpath(target),
                                          tags=self.filemeta.get(str(p))["tags"],
                                          note=self.filemeta.get(str(p))["note"])
                    except Exception:
                        pass
                else:
                    shutil.move(src, target)
                    try:
                        self.filemeta.move(str(p), self._vpath(target))
                    except Exception:
                        pass
                done += 1
                self.audit.write(self._client_ip(),
                                 "copy" if copy else "move",
                                 f"{p} -> {self._vpath(target)}",
                                 user=session["username"])
            except ApiError as e:
                errors.append({"path": p, "error": e.message})
            except OSError as e:
                errors.append({"path": p, "error": str(e)})
        if done:
            self._publish(action="copy" if copy else "move",
                          name=f"{done} 项", path=dest,
                          user=session["username"])
        self._send_json(200 if not errors else 207,
                        {"ok": not errors, "done": done, "errors": errors})

    def _api_search_name(self):
        body = self._read_json()
        try:
            limit = max(1, min(int(body.get("limit", 80)), 200))
        except (TypeError, ValueError):
            limit = 80
        results = file_ops.search_names(
            self.mounts, self.cfg.show_hidden, self._vpath,
            body.get("q") or "", limit)
        self._send_json(200, {"results": results})

    # ---------- 搜索 ----------
    def _api_search(self):
        body = self._read_json()
        q = (body.get("q") or "").strip()[:128]
        try:
            limit = max(1, min(int(body.get("limit", 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        if not q:
            return self._send_json(200, {"results": []})
        if not self.cfg.enable_fulltext:
            raise ApiError(403, "全文搜索未启用")
        ql = q.lower()
        max_bytes = max(1, self.cfg.fulltext_max_file_mb) * 1024 * 1024
        results = []
        deadline = time.time() + 8
        skipped_dirs = {"__pycache__", "node_modules", ".git", ".venv", "venv"}
        for mount in self.mounts.all():
            if mount.drop or not mount.exists:
                continue
            for root, dirs, files in os.walk(mount.path):
                if time.time() > deadline:
                    break
                dirs[:] = [d for d in dirs
                           if (self.cfg.show_hidden or not is_hidden(d, os.path.join(root, d)))
                           and d.lower() not in skipped_dirs]
                for fn in files:
                    if not is_text_file(fn):
                        continue
                    if time.time() > deadline:
                        break
                    full = os.path.join(root, fn)
                    try:
                        if os.path.getsize(full) > max_bytes:
                            continue
                        with open(full, "r", encoding="utf-8",
                                  errors="ignore") as f:
                            text = f.read(max_bytes)
                    except OSError:
                        continue
                    idx = text.lower().find(ql)
                    if idx < 0:
                        continue
                    s = max(0, idx - 40)
                    e = min(len(text), idx + len(q) + 60)
                    snippet = text[s:e].replace("\n", " ")
                    rel = self._vpath(full)
                    url = "/" + urllib.parse.quote(rel.replace(os.sep, "/"))
                    results.append({"path": rel, "url": url, "snippet": snippet})
                    if len(results) >= limit:
                        return self._send_json(200, {"results": results})
        self._send_json(200, {"results": results})

    # ---------- 上传 ----------
    def _quota_check(self, session, size):
        """0 = 不限；超出时返回 413，并给出剩余 MB。"""
        uid = int(session.get("id") or 0)
        if uid <= 0:
            return
        info = self.users_db.quota_info(uid)
        limit = info["quota_bytes"]
        if limit and info["used"] + int(size) > limit:
            free_mb = max(0, limit - info["used"]) // (1024 * 1024)
            raise ApiError(413, f"存储配额不足（剩余 {free_mb} MB）")

    def _record_upload_usage(self, session, path, size):
        uid = int(session.get("id") or 0)
        if uid > 0:
            try:
                self.users_db.record_file(uid, path, size)
            except Exception:
                pass

    def _notify_upload(self, name, size):
        cb = getattr(self, "on_upload", None)
        if not cb:
            return
        try:
            cb(name, size)
        except Exception:
            pass

    def _handle_upload(self, session):
        n = self._content_length()
        try:
            self._quota_check(session, n)
        except ApiError:
            self.close_connection = True
            raise
        if n <= 0:
            raise ApiError(400, "缺少 Content-Length")
        if self.cfg.max_upload_mb and n > self.cfg.max_upload_mb * 1024 * 1024:
            self.close_connection = True
            raise ApiError(413, f"文件超过 {self.cfg.max_upload_mb} MB 限制")
        raw = self.headers.get("X-File-Name", "uploaded_file")
        name_raw = urllib.parse.unquote(raw)
        name_reason = invalid_filename_reason(name_raw)
        if name_reason:
            self.close_connection = True
            raise ApiError(400, name_reason)
        name = sanitize_filename(name_raw)
        rel_header = self.headers.get("X-Relative-Path", "")
        if rel_header:
            rel_raw = urllib.parse.unquote(rel_header)
            bad = invalid_relative_reason(rel_raw)
            if bad:
                self.close_connection = True
                raise ApiError(400, bad)
            rel = sanitize_relative_path(rel_raw)
            if not rel:
                raise ApiError(400, "非法路径")
            target_dir_rel = os.path.dirname(rel)
            base = sanitize_filename(os.path.basename(rel) or name)
        else:
            target_dir_rel = self._url_path().strip("/")
            base = name
        target_dir = self._resolve(target_dir_rel)
        mount = self.mounts.mount_of(target_dir_rel)
        if mount is None or mount.readonly:
            raise ApiError(403, "该共享位置不允许上传")
        if not os.path.isdir(target_dir):
            if rel_header:
                # 上传文件夹时客户端按 webkitRelativePath 逐个文件发送，
                # 服务端需要把中间目录补建出来（仍然限制在共享目录内）。
                try:
                    os.makedirs(target_dir, exist_ok=True)
                except OSError as e:
                    raise ApiError(500, f"创建目录失败: {e}")
            else:
                raise ApiError(404, "目标目录不存在")
        stem, ext = os.path.splitext(base)
        dst = os.path.join(target_dir, base)
        k = 1
        while os.path.exists(dst):
            dst = os.path.join(target_dir, f"{stem}_{k}{ext}")
            k += 1
        ip = self._client_ip()
        try:
            with open(dst, "wb") as f:
                read = 0
                while read < n:
                    chunk = self.rfile.read(min(STREAM_CHUNK, n - read))
                    if not chunk:
                        break
                    wait = self.rate_limiter.wait_seconds(self._rate_key(), len(chunk))
                    if wait > 0:
                        time.sleep(wait)
                    f.write(chunk)
                    read += len(chunk)
        except Exception as e:
            try:
                if os.path.exists(dst):
                    os.remove(dst)
            except OSError:
                pass
            raise ApiError(500, f"写入失败: {e}")
        if read != n:
            try:
                os.remove(dst)
            except OSError:
                pass
            self.close_connection = True
            raise ApiError(400, "上传数据不完整")
        try:
            sha = upstore.hash_file(dst)
            expect = (self.headers.get("X-Content-SHA256") or "").strip().lower()
            if expect and len(expect) == 64 and sha.lower() != expect:
                try:
                    os.remove(dst)
                except OSError:
                    pass
                raise ApiError(400, "文件校验失败，请重试")
            upstore.remember_hash(UPLOAD_TMP, sha, dst, read)
        except OSError:
            pass
        self.metrics.inc("uploads_total")
        self.metrics.inc("bytes_received", read)
        vpath = self._vpath(dst)
        self._record_upload_usage(session, vpath, read)
        self.audit.write(ip, "upload", vpath,
                         size=read, user=session["username"])
        self._publish(action="upload", name=os.path.basename(dst),
                      size=read, instant=False)
        self._notify_upload(os.path.basename(dst), read)
        self._send_json(200, {"ok": True, "name": os.path.basename(dst)})


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128
    max_workers = 64
    _sem = None

    def process_request(self, request, client_address):
        if self._sem is None:
            self._sem = threading.BoundedSemaphore(self.max_workers)
        self._sem.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self._sem.release()
            raise

    def shutdown_request(self, request):
        try:
            super().shutdown_request(request)
        finally:
            if self._sem is not None:
                try:
                    self._sem.release()
                except ValueError:
                    pass


def create_server(cfg, logs, audit=None, users_db=None, shares=None,
                  mounts=None, trash=None, filemeta=None, on_upload=None,
                  file_requests=None, nearby=None):
    configure_temp(cfg)
    try:
        upstore.cleanup_index(UPLOAD_TMP, older_than=3600)
        upstore.cleanup_hashes(UPLOAD_TMP)
    except Exception:
        pass
    mount_mgr = mounts or MountManager.from_config(cfg)
    trash_mgr = trash or Trash(days=getattr(cfg, "trash_days", 30),
                               max_mb=getattr(cfg, "trash_max_mb", 5120))
    if not cfg.audit_hmac_key:
        # 首次启动自动生成审计导出密钥，保证 CSV 签名默认可用。
        cfg.audit_hmac_key = secrets.token_hex(32)
        try:
            cfg.save()
        except Exception:
            pass
    if audit is not None and not getattr(audit, "sign_key", ""):
        audit.sign_key = cfg.audit_hmac_key
    Handler = type("BoundHandler", (LanShareHandler,), {
        "cfg": cfg, "logs": logs,
        "audit": audit or AuditLog(enabled=cfg.audit_enabled,
                                   sign_key=cfg.audit_hmac_key),
        "users_db": users_db or UserDB(),
        "shares": shares or ShareManager(),
        "mounts": mount_mgr,
        "trash": trash_mgr,
        "filemeta": filemeta or FileMeta(),
        "file_requests": file_requests or FileRequests(),
        "nearby": nearby or NearbyStore(),
        "on_upload": on_upload,
        "throttle": LoginThrottle(),
        "rate_limiter": RateLimiter(cfg.rate_limit_mbps * 1024 * 1024 // 8),
        "conn_limiter": ConnectionLimiter(cfg.max_connections_per_ip),
        "thumbs": ThumbnailCache(THUMB_TMP),
        "metrics": Metrics(),
        "mdns": None,
    })
    first_dir = mount_mgr.mounts[0].path if mount_mgr.mounts else os.getcwd()
    httpd = ThreadingHTTPServer(("0.0.0.0", cfg.port),
                                partial(Handler, directory=first_dir))
    httpd.mounts = mount_mgr
    httpd.trash = trash_mgr
    try:
        Handler.users_db.purge_expired()
    except Exception:
        pass
    try:
        trash_mgr.auto_purge()
    except Exception:
        pass
    try:
        out_dir = (getattr(cfg, "backup_dir", "") or "").strip() or \
            data_path("backups")
        backup_mod.start_worker(
            int(getattr(cfg, "backup_interval_hours", 0) or 0), out_dir,
            config_file=CONFIG_FILE,
            users_db=Handler.users_db.path,
            shares_file=getattr(Handler.shares, "path", ""),
            audit_file=getattr(Handler.audit, "path", ""),
            keep=int(getattr(cfg, "backup_keep", 7) or 7))
    except Exception:
        pass
    httpd.max_workers = max(32, min(int(getattr(cfg, "max_workers", 64)), 256))
    httpd._sem = threading.BoundedSemaphore(httpd.max_workers)
    if getattr(cfg, "tls_enabled", False):
        ctx = tls_mod.make_context(getattr(cfg, "tls_cert", ""),
                                   getattr(cfg, "tls_key", ""))
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        httpd._tls_active = True
        Handler._tls_active = True
        # 端口被 https 占用时，明文健康检查会失败，这里只记录
        Handler.server_version = f"LanSharePro/{VERSION}"
    # 启动 mDNS
    if cfg.use_mdns:
        adv = MdnsAdvertiser(cfg.mdns_hostname, cfg.port,
                             getattr(cfg, "lan_ip", "") or "")
        if adv.start():
            Handler.mdns = adv
            httpd._mdns = adv
    if getattr(cfg, "discovery_enabled", True):
        try:
            beacon = discovery.Beacon(
                getattr(cfg, "device_name", "") or None, cfg.port, VERSION)
            beacon.start()
            httpd._beacon = beacon
        except Exception:
            pass
    if getattr(cfg, "adguard_auto", False) and \
            getattr(cfg, "adguard_url", ""):
        def _ag_sync():
            try:
                ok, msg = dns_sync.sync_rewrite(cfg)
                logs.put(f"[系统] AdGuard 同步：{msg}")
            except Exception as e:
                logs.put(f"[警告] AdGuard 同步失败：{e}")
        threading.Thread(target=_ag_sync, daemon=True).start()
    return httpd


def stop_server(httpd):
    if httpd is None:
        return
    if getattr(httpd, "_mdns", None):
        httpd._mdns.stop()
    if getattr(httpd, "_beacon", None):
        httpd._beacon.stop()
    httpd.shutdown()
    httpd.server_close()