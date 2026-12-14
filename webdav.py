"""最小可用的 WebDAV 服务（挂在 /dav/）。

目的：Windows 资源管理器 / rclone / 手机文件管理器可以直接把共享挂成网盘，
不用浏览器。覆盖资源管理器实际会用到的动词：

    OPTIONS / PROPFIND / GET / HEAD / PUT / MKCOL / DELETE /
    MOVE / COPY / LOCK / UNLOCK / PROPPATCH

鉴权用 HTTP Basic（用户名密码就是 LanShare 账号）。注意 Windows 自带的
WebClient 默认只对 HTTPS 发 Basic 凭据；如果映射网络驱动器要密码，需要把
``HKLM\\SYSTEM\\CurrentControlSet\\Services\\WebClient\\Parameters\\BasicAuthLevel``
改成 2，或者用 rclone / WinSCP 这类客户端。
"""
import base64
import activity_bus
import os
import re
import threading
import shutil
import time
import urllib.parse
from email.utils import formatdate
from xml.sax.saxutils import escape as xml_escape
from utils import parse_range, is_hidden


def _dav_publish(action, name, user):
    try:
        activity_bus.BUS.publish(action=action, name=name,
                                 user=(user or {}).get("username", "dav"),
                                 device="WebDAV")
    except Exception:
        pass

DAV_PREFIX = "/dav"
DAV_METHODS = ("OPTIONS, GET, HEAD, PROPFIND, PUT, MKCOL, DELETE, MOVE, "
               "COPY, LOCK, UNLOCK, PROPPATCH")
_PROPFIND_PROPS = ("displayname", "resourcetype", "getcontentlength",
                   "getlastmodified", "getcontenttype", "creationdate")


class WebDavMixin:
    # 进程内锁表：Windows 映射盘写入前要求 LOCK，这里给一个假锁即可
    _dav_locks = {}          # token -> (path, expires)
    _dav_lock_mu = threading.Lock()

    # ---------- 基础 ----------
    @staticmethod
    def _norm_lock_path(path: str) -> str:
        return "/" + path.strip("/")

    def _dav_lock_token(self):
        header = self.headers.get("If") or ""
        m = re.search(r"opaquelocktoken:[A-Za-z0-9]+", header)
        if m:
            return m.group(0)
        return (self.headers.get("Lock-Token") or "").strip("<> ")

    def _dav_lock_seconds(self) -> int:
        """Timeout: Second-600 / Infinite；夹在 60 秒到 24 小时。"""
        raw = (self.headers.get("Timeout") or "").strip()
        if raw.lower() == "infinite":
            return 86400
        m = re.search(r"Second-(\d+)", raw, re.I)
        try:
            return min(max(int(m.group(1)), 60), 86400) if m else 3600
        except (TypeError, ValueError):
            return 3600

    def _dav_find_lock(self, path: str):
        p = self._norm_lock_path(path)
        now = time.time()
        with self._dav_lock_mu:
            for tok, (locked, exp) in list(self._dav_locks.items()):
                if exp < now:
                    self._dav_locks.pop(tok, None)
                    continue
                if self._norm_lock_path(locked) == p:
                    return tok, exp
        return None, 0

    def _dav_lock_body(self, token: str, timeout: int) -> bytes:
        return ('<?xml version="1.0" encoding="utf-8"?>'
                '<D:prop xmlns:D="DAV:"><D:lockdiscovery><D:activelock>'
                '<D:locktype><D:write/></D:locktype>'
                '<D:lockscope><D:exclusive/></D:lockscope>'
                '<D:depth>infinity</D:depth>'
                f'<D:timeout>Second-{timeout}</D:timeout>'
                f'<D:locktoken><D:href>{token}</D:href></D:locktoken>'
                '</D:activelock></D:lockdiscovery></D:prop>').encode("utf-8")

    def _dav_locked_by_other(self, path: str) -> bool:
        mine = self._dav_lock_token()
        now = time.time()
        p = self._norm_lock_path(path)
        with self._dav_lock_mu:
            for tok, (locked, exp) in list(self._dav_locks.items()):
                if exp < now:
                    self._dav_locks.pop(tok, None)
                    continue
                lp = self._norm_lock_path(locked)
                if (p == lp or p.startswith(lp.rstrip("/") + "/")) \
                        and tok != mine:
                    return True
        return False

    def _dav_reject_locked(self, path: str) -> bool:
        if self._dav_locked_by_other(path):
            self._dav_drain()   # 吃掉请求体，保持 keep-alive 干净
            self._dav_write(423, b"Locked", "text/plain")
            return True
        return False

    def _dav_rel(self):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if path == DAV_PREFIX:
            return ""
        return path[len(DAV_PREFIX):].strip("/")

    def _dav_user(self):
        header = self.headers.get("Authorization") or ""
        if not header.lower().startswith("basic "):
            return None
        try:
            raw = base64.b64decode(header[6:].strip()).decode("utf-8")
        except Exception:
            return None
        username, _, password = raw.partition(":")
        return self.users_db.verify(username, password)

    def _dav_drain(self):
        """把没读的请求体读掉，保持 keep-alive 连接干净。"""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        n = min(max(n, 0), 8 * 1024 * 1024)
        while n > 0:
            chunk = self.rfile.read(min(65536, n))
            if not chunk:
                break
            n -= len(chunk)

    @staticmethod
    def _dav_can_write(user):
        return str((user or {}).get("role") or "viewer") in ("admin", "editor")

    @staticmethod
    def _dav_acl_ok(mount, user, write=False):
        if mount is None:
            return False
        username = str((user or {}).get("username") or "")
        role = str((user or {}).get("role") or "viewer")
        return mount.can_write(username, role) if write else mount.can_read(
            username, role)

    @staticmethod
    def _dav_etag(st):
        return '"%d-%d"' % (int(getattr(st, "st_mtime_ns", 0)),
                            int(getattr(st, "st_size", 0)))

    def _dav_require(self):
        if self._lan_blocked():
            return self._send_status(403, "仅允许局域网访问")
        user = self._dav_user()
        if user is None:
            self._dav_drain()
            body = b"Authentication required"
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="LanShare"')
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return None
        return user

    def _dav_resolve(self, rel):
        """相对 /dav 的路径 → (mount, vpath, local)。

        单默认挂载时根就是该目录；多挂载时根是挂载列表，第一级为别名。
        """
        only = self._dav_default_mount()
        if not rel:
            if only is not None:
                return only, "", only.path
            return None, "", None
        if only is not None:
            vp = self.mounts.vpath(only, rel)
            return only, vp, self.mounts.resolve(vp)
        head, _, tail = rel.partition("/")
        mount = self.mounts.by_label(head)
        if mount is None:
            return None, "", None
        if not tail:
            return mount, self.mounts.vpath(mount), mount.path
        vp = self.mounts.vpath(mount, tail)
        return mount, vp, self.mounts.resolve(vp)

    def _dav_href(self, vp):
        return DAV_PREFIX + "/" + urllib.parse.quote(vp) + (
            "" if vp.endswith("/") else "")

    def _dav_skip(self, name, local):
        return (not self.cfg.show_hidden) and is_hidden(name, local)

    def _dav_default_mount(self):
        """只有一个未命名挂载时，让 /dav/ 直接等于该目录。

        多挂载仍以 /dav/<别名>/ 区分；单挂载走根路径，Windows 映射后才能
        在根上新建/改名/删除，而不必先进入一层看不见的别名目录。
        """
        mounts = self.mounts.all()
        if len(mounts) == 1 and not mounts[0].alias:
            return mounts[0]
        return None

    def _dav_write(self, status, body=b"", ctype="application/xml; charset=utf-8",
                   extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("DAV", "1,2")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if body and self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    # ---------- 动词 ----------
    def do_OPTIONS(self):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if path == DAV_PREFIX or path.startswith(DAV_PREFIX + "/"):
            self.send_response(200)
            self.send_header("DAV", "1,2")
            self.send_header("MS-Author-Via", "DAV")
            self.send_header("Allow", DAV_METHODS)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Allow", "GET, HEAD, POST, DELETE, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_PROPFIND(self):
        self._dav_drain()
        user = self._dav_require()
        if user is None:
            return
        rel = self._dav_rel()
        depth = (self.headers.get("Depth") or "1").strip().lower()
        if depth not in ("0", "1", "infinity"):
            depth = "1"
        only = self._dav_default_mount()
        if rel == "" and only is not None:
            local = only.path
            if not self._dav_acl_ok(only, user):
                return self._dav_write(403, b"Forbidden", "text/plain")
            if not os.path.isdir(local):
                return self._dav_write(404, b"Not found", "text/plain")
            responses = [self._dav_entry(only.label, "", local, True,
                                         href="")]
            if depth != "0":
                try:
                    entries = sorted(os.listdir(local))
                except OSError:
                    entries = []
                for name in entries:
                    if not name:
                        continue
                    child = os.path.join(local, name)
                    if self._dav_skip(name, child):
                        continue
                    is_dir = os.path.isdir(child)
                    responses.append(self._dav_entry(
                        name, name, child, is_dir,
                        href=name + ("/" if is_dir else "")))
            return self._dav_send_props(responses)
        if rel == "":
            responses = [self._dav_entry(m.label, "", m.path, True,
                                         href=m.label + "/")
                         for m in self.mounts.all()
                         if self._dav_acl_ok(m, user)]
            if not responses:
                return self._dav_write(403, b"Forbidden", "text/plain")
            return self._dav_send_props(responses)
        mount, vp, local = self._dav_resolve(rel)
        if mount is None or not local:
            return self._dav_write(404, b"Not found", "text/plain")
        if not self._dav_acl_ok(mount, user):
            return self._dav_write(403, b"Forbidden", "text/plain")
        if not os.path.exists(local):
            return self._dav_write(404, b"Not found", "text/plain")
        responses = [self._dav_entry(os.path.basename(local.rstrip("/\\")),
                                     vp, local, os.path.isdir(local))]
        if os.path.isdir(local) and depth != "0":
            try:
                entries = sorted(os.listdir(local))
            except OSError:
                entries = []
            for name in entries:
                if not name:
                    continue
                child = os.path.join(local, name)
                if self._dav_skip(name, child):
                    continue
                cvp = vp.rstrip("/") + "/" + name
                responses.append(self._dav_entry(name, cvp.rstrip("/"), child,
                                                 os.path.isdir(child),
                                                 href=cvp + ("/" if os.path.isdir(child) else "")))
        return self._dav_send_props(responses)

    def _dav_entry(self, name, vp, local, is_dir, href=None):
        st = None
        try:
            st = os.stat(local)
        except OSError:
            pass
        mtime = formatdate(st.st_mtime, usegmt=True) if st else ""
        ctime = formatdate(st.st_ctime, usegmt=True) if st else ""
        size = str(st.st_size) if (st and not is_dir) else "0"
        if href is None:
            href = (vp + "/") if is_dir else vp
        lock_tok, lock_exp = self._dav_find_lock(vp)
        lock_xml = ""
        if lock_tok:
            left = max(60, int(lock_exp - time.time()))
            lock_xml = (
                "<D:lockdiscovery><D:activelock>"
                "<D:locktype><D:write/></D:locktype>"
                "<D:lockscope><D:exclusive/></D:lockscope>"
                "<D:depth>infinity</D:depth>"
                f"<D:timeout>Second-{left}</D:timeout>"
                f"<D:locktoken><D:href>{xml_escape(lock_tok)}</D:href>"
                "</D:locktoken></D:activelock></D:lockdiscovery>")
        parts = [
            f"<D:response><D:href>{DAV_PREFIX}/" + urllib.parse.quote(href) +
            "</D:href><D:propstat><D:prop>",
            "<D:displayname>" + xml_escape(name) + "</D:displayname>",
            "<D:resourcetype>" + ("<D:collection/>" if is_dir else "") +
            "</D:resourcetype>",
            f"<D:getcontentlength>{size}</D:getcontentlength>",
            "<D:getetag>" + (self._dav_etag(st) if st else "") + "</D:getetag>",
            f"<D:getlastmodified>{mtime}</D:getlastmodified>",
            f"<D:creationdate>{ctime}</D:creationdate>",
            "<D:getcontenttype>" + ("httpd/unix-directory" if is_dir
                                    else "application/octet-stream") +
            "</D:getcontenttype>",
            "<D:supportedlock><D:lockentry><D:lockscope><D:exclusive/>"
            "</D:lockscope><D:locktype><D:write/></D:locktype>"
            "</D:lockentry></D:supportedlock>",
            lock_xml,
            "</D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>",
            "</D:response>",
        ]
        return "".join(parts)

    def _dav_send_props(self, responses):
        body = ('<?xml version="1.0" encoding="utf-8"?>\n'
                '<D:multistatus xmlns:D="DAV:">' + "".join(responses) +
                "</D:multistatus>").encode("utf-8")
        self._dav_write(207, body)

    def do_PUT(self):
        user = self._dav_require()
        if user is None:
            return
        if not self._dav_can_write(user):
            self._dav_drain()
            return self._dav_write(403, b"Read only", "text/plain")
        if self._dav_reject_locked(self._dav_rel()):
            return
        mount, vp, local = self._dav_resolve(self._dav_rel())
        if mount is None or not local:
            self._dav_drain()
            return self._dav_write(409, b"No collection", "text/plain")
        if not self._dav_acl_ok(mount, user, write=True):
            self._dav_drain()
            return self._dav_write(403, b"Forbidden", "text/plain")
        if mount.readonly or mount.drop:
            self._dav_drain()
            return self._dav_write(403, b"Read only", "text/plain")
        if os.path.isdir(local):
            self._dav_drain()
            return self._dav_write(405, b"Is a collection", "text/plain")
        parent = os.path.dirname(local)
        if not os.path.isdir(parent):
            self._dav_drain()
            return self._dav_write(409, b"Parent missing", "text/plain")
        existed = os.path.exists(local)
        tmp = local + ".davtmp"
        try:
            if not self._dav_put_body(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                return self._dav_write(400, b"Bad body", "text/plain")
            try:
                os.replace(tmp, local)
            except OSError:
                # Explorer/WebClient 会先建一个 0 字节占位文件并保持打开，
                # 此时 rename 会 PermissionError；直接写入同一个目标文件。
                with open(local, "r+b") as dst, open(tmp, "rb") as src:
                    dst.seek(0)
                    dst.truncate()
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                os.remove(tmp)
        except OSError as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return self._dav_write(500, str(e).encode(), "text/plain")
        _dav_publish("dav_upload", os.path.basename(vp), user)
        self.audit.write(self._client_ip(), "dav_put", vp,
                         user=user.get("username", "dav"))
        self._dav_write(204 if existed else 201)

    def _dav_put_body(self, path):
        """按 Content-Length 流式落盘，避免大文件整包进内存。"""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
                data = self._dav_body()
                with open(path, "wb") as f:
                    f.write(data)
                return True
            with open(path, "wb") as f:
                pass
            return True
        max_mb = int(getattr(self.cfg, "max_upload_mb", 0) or 0)
        if max_mb and length > max_mb * 1024 * 1024:
            return False
        remaining = length
        with open(path, "wb") as f:
            while remaining > 0:
                chunk = self.rfile.read(min(1024 * 1024, remaining))
                if not chunk:
                    return False
                f.write(chunk)
                remaining -= len(chunk)
        return True

    def _dav_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length:
            return self.rfile.read(length)
        if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
            chunks = []
            while True:
                line = self.rfile.readline(65536).strip()
                if not line:
                    break
                try:
                    size = int(line.split(b";")[0], 16)
                except ValueError:
                    return b""
                if size == 0:
                    self.rfile.readline(65536)
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        return b""

    def do_MKCOL(self):
        self._dav_drain()
        user = self._dav_require()
        if user is None:
            return
        if not self._dav_can_write(user):
            return self._dav_write(403, b"Read only", "text/plain")
        mount, vp, local = self._dav_resolve(self._dav_rel())
        if mount is None or not local:
            return self._dav_write(409, b"No collection", "text/plain")
        if not self._dav_acl_ok(mount, user, write=True):
            return self._dav_write(403, b"Forbidden", "text/plain")
        if mount.readonly:
            return self._dav_write(403, b"Read only", "text/plain")
        if os.path.exists(local):
            return self._dav_write(405, b"Already exists", "text/plain")
        try:
            os.makedirs(local)
        except OSError as e:
            return self._dav_write(409, str(e).encode(), "text/plain")
        _dav_publish("dav_mkdir", os.path.basename(vp), user)
        self.audit.write(self._client_ip(), "dav_mkcol", vp,
                         user=user.get("username", "dav"))
        self._dav_write(201)

    def do_DELETE_DAV(self):
        self._dav_drain()
        user = self._dav_require()
        if user is None:
            return
        if not self._dav_can_write(user):
            self._dav_drain()
            return self._dav_write(403, b"Read only", "text/plain")
        if self._dav_reject_locked(self._dav_rel()):
            return
        mount, vp, local = self._dav_resolve(self._dav_rel())
        if mount is None or not local or not os.path.exists(local):
            return self._dav_write(404, b"Not found", "text/plain")
        if not self._dav_acl_ok(mount, user, write=True):
            return self._dav_write(403, b"Forbidden", "text/plain")
        if mount.readonly or mount.drop:
            return self._dav_write(403, b"Read only", "text/plain")
        if os.path.normcase(os.path.realpath(local)) == \
                os.path.normcase(os.path.realpath(mount.path)):
            return self._dav_write(403, b"Cannot delete root", "text/plain")
        try:
            self.trash.move_in(local, vp, user.get("username", "dav"),
                               self._client_ip())
        except OSError as e:
            return self._dav_write(500, str(e).encode(), "text/plain")
        _dav_publish("dav_delete", os.path.basename(vp), user)
        self.audit.write(self._client_ip(), "dav_delete", vp,
                         user=user.get("username", "dav"))
        self._dav_write(204)

    def _dav_destination(self):
        dest = self.headers.get("Destination") or ""
        if not dest:
            return None, None, None, None
        parsed = urllib.parse.urlparse(dest)
        path = urllib.parse.unquote(parsed.path or "")
        if path.startswith(DAV_PREFIX):
            dest_rel = path[len(DAV_PREFIX):].strip("/")
        else:
            return None, None, None, None
        return self._dav_resolve(dest_rel)

    def do_MOVE_DAV(self, copy=False):
        self._dav_drain()
        user = self._dav_require()
        if user is None:
            return
        if not self._dav_can_write(user):
            self._dav_drain()
            return self._dav_write(403, b"Read only", "text/plain")
        if self._dav_reject_locked(self._dav_rel()):
            return
        mount, vp, local = self._dav_resolve(self._dav_rel())
        dmount, dvp, dlocal = self._dav_destination()
        if mount is None or dmount is None or not local or not dlocal:
            return self._dav_write(409, b"Bad destination", "text/plain")
        if not self._dav_acl_ok(mount, user, write=True) or \
                not self._dav_acl_ok(dmount, user, write=True):
            return self._dav_write(403, b"Forbidden", "text/plain")
        if not os.path.exists(local):
            return self._dav_write(404, b"Not found", "text/plain")
        if mount.readonly or dmount.readonly or mount.drop or dmount.drop:
            return self._dav_write(403, b"Read only", "text/plain")
        if os.path.exists(dlocal):
            overwrite = (self.headers.get("Overwrite") or "T").upper() != "F"
            if not overwrite:
                return self._dav_write(412, b"Exists", "text/plain")
            if os.path.isdir(dlocal):
                shutil.rmtree(dlocal, ignore_errors=True)
            else:
                try:
                    os.remove(dlocal)
                except OSError:
                    pass
        existed_target = os.path.exists(dlocal)
        try:
            os.makedirs(os.path.dirname(dlocal) or ".", exist_ok=True)
            if copy:
                if os.path.isdir(local):
                    shutil.copytree(local, dlocal)
                else:
                    shutil.copy2(local, dlocal)
            else:
                shutil.move(local, dlocal)
        except OSError as e:
            return self._dav_write(500, str(e).encode(), "text/plain")
        _dav_publish("dav_copy" if copy else "dav_move", os.path.basename(vp), user)
        self.audit.write(self._client_ip(),
                         "dav_copy" if copy else "dav_move",
                         f"{vp} -> {dvp}", user=user.get("username", "dav"))
        self._dav_write(204 if existed_target else 201)

    def do_LOCK(self):
        self._dav_drain()
        if self._dav_require() is None:
            return
        path = self._dav_rel()
        mine = self._dav_lock_token()
        now = time.time()
        timeout = self._dav_lock_seconds()
        with self._dav_lock_mu:
            for tok, (locked, exp) in list(self._dav_locks.items()):
                if exp < now:
                    self._dav_locks.pop(tok, None)
                    continue
                if self._norm_lock_path(locked) == self._norm_lock_path(path) \
                        and tok != mine:
                    return self._dav_write(423, b"Locked", "text/plain")
            token = mine if mine.startswith("opaquelocktoken:") else (
                "opaquelocktoken:" + base64.b16encode(
                    os.urandom(8)).decode().lower())
            self._dav_locks[token] = (path, now + timeout)
        _dav_publish("dav_lock", os.path.basename(path), None)
        body = self._dav_lock_body(token, timeout)
        self._dav_write(200, body, extra={"Lock-Token": "<" + token + ">"})

    def do_UNLOCK(self):
        self._dav_drain()
        if self._dav_require() is None:
            return
        token = (self.headers.get("Lock-Token") or "").strip("<> ")
        if not token:
            return self._dav_write(400, b"Lock-Token required", "text/plain")
        with self._dav_lock_mu:
            locked = self._dav_locks.get(token)
            if not locked:
                return self._dav_write(409, b"No such lock", "text/plain")
            if self._norm_lock_path(locked[0]) != self._norm_lock_path(
                    self._dav_rel()):
                return self._dav_write(409, b"Wrong lock path", "text/plain")
            self._dav_locks.pop(token, None)
        _dav_publish("dav_unlock", os.path.basename(self._dav_rel()), None)
        self._dav_write(204)

    def do_PROPPATCH(self):
        self._dav_drain()
        user = self._dav_require()
        if user is None:
            return
        if not self._dav_can_write(user):
            return self._dav_write(403, b"Read only", "text/plain")
        if self._dav_reject_locked(self._dav_rel()):
            return
        body = ('<?xml version="1.0" encoding="utf-8"?>'
                '<D:multistatus xmlns:D="DAV:"><D:response><D:href>' +
                xml_escape(self.path) + '</D:href><D:propstat><D:prop/>'
                '<D:status>HTTP/1.1 200 OK</D:status></D:propstat>'
                '</D:response></D:multistatus>').encode("utf-8")
        self._dav_write(207, body)

    def do_HEAD(self):
        if not self._dav_rel() and urllib.parse.unquote(
                urllib.parse.urlparse(self.path).path).rstrip("/") != DAV_PREFIX:
            return self.send_error(405)
        if self._dav_require() is None:
            return
        mount, vp, local = self._dav_resolve(self._dav_rel())
        if not local or not os.path.isfile(local):
            return self._dav_write(404, b"Not found", "text/plain")
        try:
            st = os.stat(local)
        except OSError:
            return self._dav_write(404, b"Not found", "text/plain")
        self.send_response(200)
        self.send_header("Content-Length", str(st.st_size))
        self.send_header("Last-Modified", formatdate(st.st_mtime, usegmt=True))
        self.send_header("ETag", self._dav_etag(st))
        self.send_header("Content-Type", self.guess_type(local))
        self.send_header("DAV", "1,2")
        self.end_headers()

    def _dav_serve_file(self, local, vp):
        """WebDAV 的 GET：复用普通下载逻辑，但鉴权走 Basic。"""
        try:
            f = open(local, "rb")
        except OSError:
            return self._dav_write(404, b"Not found", "text/plain")
        try:
            st = os.fstat(f.fileno())
            size = st.st_size
            rng = parse_range(self.headers.get("Range"), size)
            if rng == "invalid":
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if rng:
                start, end = rng
                self.send_response(206)
                self.send_header("Content-Range",
                                 "bytes %d-%d/%d" % (start, end, size))
                length = end - start + 1
                f.seek(start)
            else:
                self.send_response(200)
                length = size
            self.send_header("Content-Type", self.guess_type(local))
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("ETag", self._dav_etag(st))
            self.end_headers()
            remaining = length
            while remaining > 0:
                data = f.read(min(256 * 1024, remaining))
                if not data:
                    break
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(data)
        finally:
            f.close()
