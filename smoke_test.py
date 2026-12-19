"""端到端冒烟测试：真实起服务，用 HTTP 走一遍关键路径。

python smoke_test.py
"""
import hashlib
import http.client
import json
import os
import queue
import tempfile
import threading
import time

from audit import AuditLog
from config import Config
import server as srv
from server import create_server, stop_server
from share import ShareManager
from trash import Trash
from users import UserDB
from version import VERSION

PORT = 8899
HOST = "127.0.0.1"

PASS = []
FAIL = []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


class Client:
    def __init__(self, port=PORT):
        self.port = port
        self.conn = http.client.HTTPConnection(HOST, self.port, timeout=10)
        self.cookies = {}

    def _reconnect(self):
        self.conn.close()
        self.conn = http.client.HTTPConnection(HOST, self.port, timeout=10)

    def request(self, method, path, body=None, headers=None):
        for attempt in (1, 2):
            try:
                return self._request_once(method, path, body, headers)
            except (http.client.RemoteDisconnected, ConnectionResetError,
                    BrokenPipeError, ConnectionAbortedError):
                # 服务端在错误响应后会主动断开 keep-alive 连接，重连一次
                if attempt == 2:
                    raise
                self._reconnect()

    def _request_once(self, method, path, body=None, headers=None):
        h = dict(headers or {})
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
        if body is not None:
            h["Content-Length"] = str(len(body))
        self.conn.request(method, path, body=body, headers=h)
        resp = self.conn.getresponse()
        data = resp.read()
        for k, v in resp.getheaders():
            if k.lower() == "set-cookie":
                part = v.split(";")[0]
                key, _, val = part.partition("=")
                self.cookies[key.strip()] = val.strip()
        return resp.status, data, dict((k.lower(), v) for k, v in resp.getheaders())

    def json(self, method, path, body=None, headers=None):
        st, data, hdr = self.request(method, path, body, headers)
        try:
            return st, json.loads(data or b"{}"), hdr
        except json.JSONDecodeError:
            return st, {"_raw": data[:200]}, hdr


def main():
    tmp = tempfile.mkdtemp(prefix="lanshare_smoke_")
    share_dir = os.path.join(tmp, "share")
    os.makedirs(os.path.join(share_dir, "sub"))
    with open(os.path.join(share_dir, "hello.txt"), "wb") as f:
        f.write(b"hello lanshare\n" * 100)
    with open(os.path.join(share_dir, "sub", "deep.txt"), "wb") as f:
        f.write(b"deep file")
    try:
        from PIL import Image
        Image.new("RGB", (300, 200), (30, 90, 200)).save(
            os.path.join(share_dir, "pic.png"))
        Image.new("RGB", (120, 90), (200, 60, 30)).save(
            os.path.join(share_dir, "sub", "pic2.png"))
        has_pil = True
    except ImportError:
        has_pil = False

    cfg = Config()
    cfg.temp_dir = os.path.join(tmp, "cache")
    cfg.share_dir = share_dir
    cfg.port = PORT
    cfg.use_mdns = False
    cfg.enable_thumbnails = True
    cfg.audit_enabled = True

    users_db = UserDB(os.path.join(tmp, "users.db"))
    shares = ShareManager(os.path.join(tmp, "shares.json"))
    logs = queue.Queue()
    httpd = create_server(cfg, logs, AuditLog(os.path.join(tmp, "audit.jsonl")),
                          users_db, shares)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.3)

    try:
        c = Client()
        print("[初始化与登录]")
        st, data, _ = c.request("GET", "/")
        check("未初始化时显示 setup 页", st == 200 and b"auth-card" in data)
        st, body, _ = c.json("POST", "/__api__/setup",
                             {"username": "admin", "password": "admin123"})
        check("创建管理员", st == 200 and body.get("ok") is True, f"{st} {body}")
        check("setup 下发会话 Cookie", "ls_token" in c.cookies)

        st, data, _ = c.request("GET", "/")
        check("登录后能列出目录", st == 200 and "hello.txt" in data.decode(), str(st))
        check("页面包含上传区域", 'id="dropZone"' in data.decode())
        check("页面带版权", "LanShare · v" in data.decode()
          and "Chengling" not in data.decode(), "版权缺失或仍含 Chengling")
        html = data.decode()
        pos_top = html.find('class="topbar"')
        pos_lang = html.find('class="langsel"')
        pos_theme = html.find('id="themeBtn"')
        check("右键菜单挂载", 'id="ctxMenu"' in html)
        check("语言选择器在顶栏内",
              0 <= pos_top < pos_lang < pos_theme,
              f"{pos_top},{pos_lang},{pos_theme}")
        check("语言选择器不再悬浮",
              ".langsel{position:fixed" not in html
              and ".langsel-float{position:fixed" in html)

        print("[导航与文件传输]")
        st, data, _ = c.request("GET", "/sub")
        check("目录缺少斜杠时 301", st == 301, str(st))
        st, data, hdr = c.request("GET", "/sub/")
        check("子目录可访问", st == 200 and "deep.txt" in data.decode())
        st, data, hdr = c.request("GET", "/hello.txt")
        check("下载文件 200", st == 200 and data.startswith(b"hello lanshare"))
        check("响应带 Content-Length", "content-length" in hdr)
        st, data, hdr = c.request("GET", "/hello.txt", headers={"Range": "bytes=0-9"})
        check("Range 请求返回 206", st == 206 and data == b"hello lans", f"{st} {data!r}")
        st, data, hdr = c.request("GET", "/hello.txt", headers={"Range": "bytes=999999-"})
        check("越界 Range 返回 416", st == 416, str(st))
        st, data, hdr = c.request("GET", "/hello.txt",
                                  headers={"Range": "bytes=0-4",
                                           "If-Range": "\"bogus\""})
        check("If-Range 不匹配退回整文件", st == 200
              and len(data) == len(b"hello lanshare\n" * 100), str(st))
        st, data, hdr = c.request("HEAD", "/hello.txt")
        check("HEAD 文件返回头不返体",
              st == 200 and data == b""
              and hdr.get("content-length") == str(len(b"hello lanshare\n" * 100)),
              f"{st} {hdr.get('content-length')}")
        st, data, hdr = c.request("GET", "/hello.txt")
        etag_file = hdr.get("etag", "")
        st, data, hdr = c.request("GET", "/hello.txt",
                                  headers={"If-None-Match": etag_file})
        check("文件 ETag 命中 304",
              bool(etag_file) and st == 304 and data == b"", str(st))
        st, body, _ = c.json("GET", "/healthz")
        st, data, hdr = c.request(
            "GET", "/__api__/admin/info", headers={"Accept-Encoding": "gzip"})
        import gzip as _gzip
        info = (_gzip.decompress(data) if hdr.get("content-encoding") == "gzip"
                else data)
        check("JSON 按需 gzip",
              st == 200 and hdr.get("content-encoding") == "gzip"
              and b'"port"' in info, str(hdr.get("content-encoding")))
        check("健康检查接口", st == 200 and body.get("status") == "ok",
              f"{st} {str(body)[:80]}")

        # 同一连接连续请求（keep-alive 生效时不会报错）
        st1, _, _ = c.request("GET", "/")
        st2, _, _ = c.request("GET", "/sub/")
        check("keep-alive 连续请求", st1 == 200 and st2 == 200, f"{st1} {st2}")

        print("[上传]")
        payload = b"uploaded-by-smoke-test"
        st, body, _ = c.json("POST", "/",
                             headers={"X-File-Name": "up%2Etxt",
                                      "Content-Type": "application/octet-stream"})
        # 上面的请求没有 body，应报错而不是崩溃
        check("空上传被拒绝", st == 400, str(st))
        bad = Client()
        st, body, _ = bad.json("POST", "/", headers={"X-File-Name": "x.txt"})
        check("未登录不能上传", st == 401, str(st))

        st, data, _ = run_upload(c, payload, "up.txt")
        check("普通上传成功", st == 200, str(st))
        check("上传后的文件存在", os.path.exists(os.path.join(share_dir, "up.txt")))

        import urllib.parse as _up
        nested = {"X-File-Name": _up.quote("a.txt"),
                  "X-Relative-Path": _up.quote("SmokeDir/sub/a.txt"),
                  "Content-Type": "application/octet-stream"}
        st, _, _ = c.request("POST", "/", body=b"nested-upload", headers=nested)
        check("文件夹上传自动建目录", st == 200 and
              os.path.exists(os.path.join(share_dir, "SmokeDir", "sub", "a.txt")),
              str(st))

        print("[实时活动 SSE]")
        cookie = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
        sconn = http.client.HTTPConnection(HOST, cfg.port, timeout=10)
        sconn.request("GET", "/__events__", headers={"Cookie": cookie})
        sresp = sconn.getresponse()
        check("SSE 握手",
              sresp.status == 200
              and sresp.getheader("content-type", "").startswith(
                  "text/event-stream"), str(sresp.status))
        sresp.fp.readline()
        st, _, _ = c.request(
            "POST", "/", body=b"activity-test",
            headers={"X-File-Name": "sse.txt",
                     "Content-Type": "application/octet-stream"})
        got = None
        import json as _json
        for _ in range(8):
            line = sresp.fp.readline()
            if line.startswith(b"data:"):
                try:
                    ev = _json.loads(line[5:].decode())
                except Exception:
                    continue
                if ev.get("action") == "upload":
                    got = ev
                    break
        check("SSE 收到上传事件", st == 200 and got is not None, str(got))
        sconn.close()

        print("[缩略图]")
        if has_pil:
            st, data, hdr = c.request("GET", "/__thumb__/pic.png")
            check("缩略图生成 200/jpeg", st == 200 and hdr.get("content-type") == "image/jpeg",
                  str(st))
            etag = hdr.get("etag", "")
            st, data, _ = c.request("GET", "/__thumb__/pic.png",
                                    headers={"If-None-Match": etag})
            check("缩略图 ETag 命中 304", st == 304 and etag, str(st))
            st, data, _ = c.request("GET", "/__thumb__/pic.png?w=120")
            try:
                from PIL import Image as _Img
                import io as _io2
                _w = _Img.open(_io2.BytesIO(data)).width
            except Exception:
                _w = 0
            check("缩略图支持指定尺寸",
                  st == 200 and 0 < _w <= 120, f"{st} {_w}")
        else:
            print("  skip (无 Pillow)")

        print("[分享：密码 + 次数]")
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 600,
                              "password": "s3cret", "max_downloads": 1})
        check("创建分享", st == 200 and body.get("token"), f"{st} {body}")
        token = body.get("token", "")
        url = f"/__share__/{token}/"

        st, data, hdr = c.request("GET", f"/__qr__/share/{token}")
        check("分享二维码接口返回 PNG",
              st == 200 and hdr.get("content-type") == "image/png"
              and data[:8] == b"\x89PNG\r\n\x1a\n", str(st))
        st, data, _ = c.request("GET", "/__qr__/share/doesnotexist123")
        check("非法分享的二维码 404", st == 404, str(st))

        guest = Client()
        st, data, hdr = guest.request("GET", url)
        check("无密码访问被拦(401)", st == 401, str(st))
        check("拦截页是密码表单", b'id="password"' in data)

        st, body, _ = guest.json("POST", f"/__share__/{token}/login",
                                 {"password": "wrong"})
        check("错误分享密码 401", st == 401, str(st))
        st, body, hdr = guest.json("POST", f"/__share__/{token}/login",
                                   {"password": "s3cret"})
        check("正确分享密码 200", st == 200, f"{st} {body}")
        check("分享授权 Cookie 已下发", any(k.startswith("ls_share_") for k in guest.cookies))

        st, data, hdr = guest.request("GET", url)
        check("授权后可下载(首次)", st == 200 and data.startswith(b"hello lanshare"), str(st))
        st, data, hdr = guest.request("GET", url)
        check("超过下载次数返回 410", st == 410, str(st))

        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "sub", "ttl": 600, "max_downloads": 0})
        dir_token = body.get("token", "")
        g2 = Client()
        st, data, _ = g2.request("GET", f"/__share__/{dir_token}/")
        check("目录分享可列目录", st == 200 and "deep.txt" in data.decode(), str(st))
        st, data, _ = g2.request("GET", f"/__share__/{dir_token}/../hello.txt")
        check("分享目录越界被拦", st in (404, 403), str(st))
        st, data, _ = g2.request("GET", f"/__share__/{dir_token}/deep.txt")
        check("分享目录内文件可下载", st == 200 and data == b"deep file", str(st))
        st, body, _ = g2.json("POST", f"/__share__/{dir_token}/login",
                              {"password": "whatever"})
        check("无密码分享登录接口不报 500", st in (200, 401), str(st))

        if has_pil:
            # 分享子目录里的图片，缩略图要能带 ?s= 取到
            st, body, _ = c.json("POST", "/__api__/share-create",
                                 {"path": "sub", "ttl": 600})
            sub_token = body.get("token", "")
            st, data, hdr = g2.request(
                "GET", f"/__thumb__/sub/pic2.png?s={sub_token}")
            check("子目录分享的缩略图可访问", st == 200, str(st))
            st, data, hdr = g2.request(
                "GET", f"/__thumb__/pic.png?s={sub_token}")
            check("分享范围外的缩略图被拒", st in (401, 404), str(st))
        else:
            print("  skip 缩略图分享检查（无 Pillow）")

        print("[只读分享页的 UI]")
        st, data, _ = g2.request("GET", f"/__share__/{dir_token}/")
        page = data.decode()
        check("分享页没有上传区", 'id="dropZone"' not in page)
        check("分享页没有删除按钮", 'id="batchDelete"' not in page)

        print("[权限与其它接口]")
        st, data, _ = guest.request("GET", "/__api__/admin/users")
        check("分享访客不能读用户列表", st == 401, str(st))
        st, body, _ = c.json("GET", "/__api__/admin/users")
        check("管理员能读用户列表", st == 200 and body.get("users"), str(st))
        st, body, _ = c.json("GET", "/__api__/admin/shares")
        check("分享列表不含密码哈希", st == 200 and all(
            "password_hash" not in s for s in body.get("shares", [])), str(body)[:200])
        print("[CSP 与分享范围]")
        st, data, hdr = c.request("GET", "/")
        check("页面带 CSP 头", st == 200 and "content-security-policy" in hdr,
              str(hdr.get("content-security-policy")))
        st, data, hdr = c.request("GET", "/")
        etag = hdr.get("etag", "")
        st2, data2, hdr2 = c.request("GET", "/",
                                     headers={"If-None-Match": etag})
        check("目录 ETag 命中 304", st == 200 and bool(etag) and st2 == 304,
              f"{st} {st2} {etag}")
        st, data, hdr = c.request("GET", "/", headers={"Accept-Encoding": "gzip"})
        import gzip as _gzip
        page = _gzip.decompress(data) if hdr.get("content-encoding") == "gzip" else data
        check("页面按需 gzip 压缩",
              st == 200 and hdr.get("content-encoding") == "gzip"
              and b"LanShare" in page, str(hdr.get("content-encoding")))
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 600,
                              "allow": "ip", "allow_ips": "127.0.0.1"})
        ip_token = body.get("token", "")
        check("创建指定 IP 分享", st == 200 and ip_token, f"{st} {body}")
        st, data, _ = c.request("GET", f"/__share__/{ip_token}/")
        check("允许的 IP 可访问分享", st == 200, str(st))
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 600,
                              "allow": "ip", "allow_ips": "10.1.2.3"})
        denied = body.get("token", "")
        st, data, _ = c.request("GET", f"/__share__/{denied}/")
        check("不允许的 IP 被拒 403", st == 403, str(st))
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 600,
                              "allow": "ip", "allow_ips": "not-an-ip"})
        check("非法 IP 被拒 400", st == 400, f"{st} {body}")

        st, data, _ = c.request("GET", "/__metrics__")
        check("本机可读指标", st == 200 and b"lanshare_" in data, str(st))

        st, body, _ = c.json("GET", "/__api__/admin/stats?days=7")
        check("审计统计接口", st == 200 and len(body.get("days", [])) == 7,
              f"{st} {str(body)[:100]}")
        st, data, hdr = c.request("GET", "/__api__/admin/backup")
        import io as _io
        import zipfile as _zip
        names = []
        if st == 200 and data[:2] == b"PK":
            names = _zip.ZipFile(_io.BytesIO(data)).namelist()
        check("配置备份下载", st == 200 and "server_config.json" in names
              and "users.db" in names and "shares.json" in names,
              f"{st} {names}")
        st, data, hdr = c.request("GET", "/__api__/admin/audit/export")
        check("审计导出 CSV",
              st == 200 and hdr.get("content-type", "").startswith("text/csv")
              and "time,user,ip,action,target,result" in data.decode("utf-8-sig"),
              str(st))
        st, body, _ = c.json("GET", "/__api__/admin/shares")
        check("分享统计字段", st == 200 and all(
            "accesses" in s and "last_at" in s
            for s in body.get("shares", [])), str(body)[:160])

        st, body, _ = c.json("POST", "/__api__/password",
                             {"old": "admin123", "new": "admin456"})
        check("修改自己的密码", st == 200, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/login",
                             {"username": "admin", "password": "admin456"})
        check("新密码可登录", st == 200, str(st))

        print("[配额]")
        users_db.create_user("quser", "pass123", "viewer", quota_mb=1)
        qc = Client()
        st, body, _ = qc.json("POST", "/__api__/login",
                              {"username": "quser", "password": "pass123"})
        check("配额用户登录", st == 200, f"{st} {body}")
        st, body, _ = qc.json("POST", "/__api__/init-upload", {
            "name": "big.bin", "size": 2 * 1024 * 1024,
            "total_chunks": 2, "chunk_size": 1024 * 1024})
        check("超出配额上传被拒 413", st == 413, f"{st} {body}")
        st, body, _ = qc.json("POST", "/__api__/init-upload", {
            "name": "small.bin", "size": 100 * 1024,
            "total_chunks": 1, "chunk_size": 100 * 1024})
        check("配额内可开始上传", st == 200 and body.get("upload_id"),
              f"{st} {body}")
        qid = [u for u in users_db.list_users()
               if u["username"] == "quser"][0]["id"]
        users_db.record_file(qid, "small.bin", 100 * 1024)
        info = users_db.quota_info(qid)
        check("配额用量已记账", info["used"] == 100 * 1024, str(info))
        users_db.drop_path("small.bin")
        info = users_db.quota_info(qid)
        check("删除后配额回冲", info["used"] == 0, str(info))

        print("[分享有效期]")
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 0})
        perm_url = body.get("url")
        st2, listed, _ = c.json("GET", "/__api__/admin/shares")
        perm_item = [x for x in listed.get("shares", [])
                     if x["token"] == body.get("token")]
        check("创建永久分享",
              st == 200 and perm_item and perm_item[0].get("permanent") is True,
              f"{st} {body} {perm_item}")
        st, data, _ = c.request("GET", perm_url)
        check("永久分享可访问", st == 200 and data.startswith(b"hello lanshare"),
              str(st))
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": 3600,
                              "max_downloads": 1})
        once_url = body.get("url")
        st2, listed, _ = c.json("GET", "/__api__/admin/shares")
        once_item = [x for x in listed.get("shares", [])
                     if x["token"] == body.get("token")]
        check("创建一次性分享",
              st == 200 and once_item and once_item[0].get("once") is True,
              f"{st} {body} {once_item}")
        st, data, _ = c.request("GET", once_url)
        check("一次性分享首次可下载", st == 200, str(st))
        st, data, _ = c.request("GET", once_url)
        check("一次性分享二次下载被拒 410", st == 410,
              f"{st} {data[:60]}")
        print("[标签与备注]")
        st, body, _ = c.json("POST", "/__api__/file-meta",
                             {"path": "hello.txt", "tags": "紧急, 合同",
                              "note": "下午发出"})
        check("写入标签与备注", st == 200 and body.get("tags") == ["紧急", "合同"],
              f"{st} {body}")
        st, body, _ = c.json("GET", "/__api__/file-meta?path=hello.txt")
        check("读取标签与备注", st == 200 and body.get("note") == "下午发出",
              f"{st} {body}")
        st, data, _ = c.request("GET", "/")
        check("列表显示标签胶囊", ">紧急<" in data.decode(), str(st))
        print("[传输增强]")
        st, body, _ = c.json("POST", "/__api__/mkdirs",
                             {"path": "pre/a/b"})
        check("预建多级目录", st == 200 and
              os.path.isdir(os.path.join(share_dir, "pre", "a", "b")),
              f"{st} {body}")
        st, data, _ = c.request(
            "POST", "/", body=b"hello",
            headers={"X-File-Name": "badhash.txt",
                     "X-Content-SHA256": "0" * 64,
                     "Content-Type": "application/octet-stream"})
        check("小文件哈希不符被拒", st == 400 and
              not os.path.exists(os.path.join(share_dir, "badhash.txt")),
              f"{st} {data[:80]}")

        payload = b"instant-dedupe-payload"
        digest = hashlib.sha256(payload).hexdigest()
        st, data, _ = c.request(
            "POST", "/", body=payload,
            headers={"X-File-Name": "origin.txt",
                     "X-Content-SHA256": digest,
                     "Content-Type": "application/octet-stream"})
        st, body, _ = c.json("POST", "/__api__/instant-upload",
                             {"name": "copy.txt", "rel": "copy.txt",
                              "size": len(payload), "sha256": digest})
        check("小文件秒传命中", st == 200 and body.get("instant") is True and
              open(os.path.join(share_dir, "copy.txt"), "rb").read() == payload,
              f"{st} {body}")

        import io as _io
        import zipfile as _zip
        zbuf = _io.BytesIO()
        with _zip.ZipFile(zbuf, "w") as z:
            z.writestr("unpacked/x.txt", "x")
            z.writestr("unpacked/sub/y.txt", "y")
        st, data, _ = c.request(
            "POST", "/", body=zbuf.getvalue(),
            headers={"X-File-Name": "bundle.zip",
                     "Content-Type": "application/octet-stream"})
        st, body, _ = c.json("POST", "/__api__/unzip",
                             {"path": "bundle.zip", "remove": True})
        check("整包上传并解压", st == 200 and body.get("files") == 2 and
              os.path.exists(os.path.join(share_dir, "unpacked", "x.txt")) and
              not os.path.exists(os.path.join(share_dir, "bundle.zip")),
              f"{st} {body}")

        evil = _io.BytesIO()
        with _zip.ZipFile(evil, "w") as z:
            z.writestr("../evil-outside.txt", "bad")
        c.request("POST", "/", body=evil.getvalue(),
                  headers={"X-File-Name": "evil.zip",
                           "Content-Type": "application/octet-stream"})
        st, body, _ = c.json("POST", "/__api__/unzip",
                             {"path": "evil.zip", "remove": True})
        check("解压路径穿越被拒绝", st == 400 and
              "不合法" in str(body.get("error", "")) and
              not os.path.exists(os.path.join(tmp, "evil-outside.txt")),
              f"{st} {body}")

        print("[4.13]")
        st, made, _ = c.json("POST", "/__api__/share-create",
                          {"path": "hello.txt", "ttl": 0})
        tok = made.get("token", "")
        st, body, _ = c.json("POST", "/__api__/shares/password",
                          {"tokens": [tok], "password": "abc123"})
        check("分享批量改密码", st == 200 and body.get("updated") == 1,
              f"{st} {body}")
        st, listing, _ = c.json("GET", "/__api__/shares")
        has = any(x.get("token") == tok and x.get("has_password")
                  for x in listing.get("shares", []))
        check("分享密码已生效", st == 200 and has, str(st))
        st, body, _ = c.json("POST", "/__api__/shares/password",
                          {"tokens": [tok], "password": ""})
        check("分享密码可清除", st == 200 and body.get("updated") == 1,
              f"{st} {body}")

        st_up, _, _ = c.request("POST", "/", body=b"device trash",
                                headers={"X-File-Name": "dev-trash.txt",
                                         "Content-Type": "application/octet-stream"})
        check("设备回收站测试文件上传", st_up == 200, str(st_up))
        st_dev, dev_body, _ = c.json("POST", "/__api__/device-name",
                                     {"name": "测试设备"})
        check("设备改名接口", st_dev == 200, f"{st_dev} {dev_body}")
        st, del_body, _ = c.json("POST", "/__api__/delete",
                                 {"path": "dev-trash.txt"})
        check("设备回收站测试文件删除", st == 200,
              f"{st} {del_body}")
        st, trash_body, _ = c.json("GET", "/__api__/trash")
        hit = [x for x in trash_body.get("items", [])
               if "dev-trash.txt" in (x.get("vpath") or
                                      (x.get("name") or ""))]
        check("回收站记录设备名",
              st == 200 and bool(hit) and hit[0].get("device") == "测试设备",
              f"{st} {str(hit[:1])} all={str(trash_body.get('items', [])[:2])}")

        st, page, _ = c.json("GET", "/__api__/admin/audit?limit=1&offset=0")
        check("审计支持分页", st == 200 and len(page.get("entries", [])) <= 1
              and page.get("total", 0) >= 1, f"{st} {str(page)[:120]}")

        print("[异常输入]")
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "hello.txt", "ttl": "abc"})
        check("非法 ttl 返回 400", st == 400, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/rename",
                             {"old": "hello.txt", "new": "../evil"})
        check("重命名越界被拒", st in (400, 403), str(st))
        st, body, _ = c.json("POST", "/__api__/search", {"q": "hello"})
        check("未开全文搜索返回 403", st == 403, str(st))
    finally:
        stop_server(httpd)
        time.sleep(0.1)

    run_mounts_and_trash()
    run_webdav()
    run_guest_mode()

    print(f"\n结果: {len(PASS)} 通过, {len(FAIL)} 失败")
    if FAIL:
        print("失败项: " + ", ".join(FAIL))
    return 1 if FAIL else 0


def run_mounts_and_trash():
    """第二台服务：多挂载（读写/只读/投递箱）+ 回收站。"""
    import urllib.parse

    def U(s):
        return urllib.parse.quote(s, safe="/")

    tmp = tempfile.mkdtemp(prefix="lanshare_mounts_")
    root_a = os.path.join(tmp, "a")
    root_b = os.path.join(tmp, "b")
    root_d = os.path.join(tmp, "drop")
    root_bulk = os.path.join(tmp, "bulk")
    for d in (root_a, root_b, root_d, root_bulk):
        os.makedirs(d)
    with open(os.path.join(root_a, "root.txt"), "wb") as f:
        f.write(b"root file")
    with open(os.path.join(root_b, "doc.txt"), "wb") as f:
        f.write(b"read only file")
    for i in range(450):
        with open(os.path.join(root_bulk, f"bulk_{i:04d}.txt"), "w") as f:
            f.write("x")

    cfg = Config()
    cfg.temp_dir = os.path.join(tmp, "cache")
    cfg.share_dir = root_a
    cfg.port = 8890
    cfg.use_mdns = False
    cfg.mounts = [
        {"alias": "", "path": root_a, "mode": "rw"},
        {"alias": "资料", "path": root_b, "mode": "ro"},
        {"alias": "投递", "path": root_d, "mode": "drop"},
        {"alias": "bulk", "path": root_bulk, "mode": "rw"},
    ]
    users_db = UserDB(os.path.join(tmp, "users.db"))
    shares = ShareManager(os.path.join(tmp, "shares.json"))
    trash = Trash(os.path.join(tmp, "trash"), days=30, max_mb=5)
    httpd = create_server(cfg, queue.Queue(), AuditLog(enabled=False),
                          users_db, shares, mounts=None, trash=trash)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.3)

    try:
        print("[多挂载]")
        c = Client(cfg.port)
        c.json("POST", "/__api__/setup",
               {"username": "admin", "password": "admin123"})
        st, data, _ = c.request("GET", "/")
        page = data.decode("utf-8", "replace")
        check("根路径显示挂载选择页",
              st == 200 and "共享位置" in page and "资料" in page and "投递" in page,
              str(st))
        check("挂载选择页的默认位置有独立入口",
              "/?mount=default" in page, page[:80])
        st, data, _ = c.request("GET", "/?mount=default")
        check("默认挂载可以从选择页打开",
              st == 200 and "root.txt" in data.decode("utf-8", "replace"), str(st))
        st, data, _ = c.request("GET", U("/资料/"))
        check("只读挂载可列目录", st == 200 and "doc.txt" in data.decode(), str(st))
        st, data, _ = c.request("GET", U("/投递/"))
        check("投递箱显示上传页", st == 200 and 'id="dz"' in data.decode(), str(st))

        st, data, _ = c.request(
            "POST", U("/资料/"), body=b"abc",
            headers={"X-File-Name": "new.txt",
                     "Content-Type": "application/octet-stream"})
        check("只读挂载拒绝上传", st == 403, str(st))
        st, body, _ = c.json("POST", "/__api__/delete", {"path": "资料/doc.txt"})
        check("只读挂载拒绝删除", st == 403, f"{st} {body}")

        st, data, _ = c.request(
            "POST", U("/投递/"), body=b"payload",
            headers={"X-File-Name": "in.txt",
                     "Content-Type": "application/octet-stream"})
        check("投递箱可以上传", st == 200, str(st))
        check("投递箱文件已落盘", os.path.exists(os.path.join(root_d, "in.txt")))
        st, data, _ = c.request("GET", U("/投递/in.txt"))
        check("投递箱不能下载", st == 403, str(st))
        st, body, _ = c.json("POST", "/__api__/share-create", {"path": "投递/in.txt"})
        check("投递箱内容不能分享", st == 400, str(st))

        st, data, _ = c.request("GET", "/root.txt")
        check("默认挂载文件可下载", st == 200 and data == b"root file", str(st))
        st, body, _ = c.json("POST", "/__api__/mkdir",
                             {"name": "新目录", "parent": "资料"})
        check("只读挂载不能建目录", st == 403, str(st))

        print("[移动 / 复制 / 全盘搜索]")
        st, body, _ = c.json("POST", "/__api__/mkdir",
                             {"name": "dst", "parent": ""})
        check("新建目标目录", st == 200, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/move",
                             {"paths": ["root.txt"], "dest": "dst"})
        check("移动文件", st == 200 and body.get("done") == 1, f"{st} {body}")
        check("移动后新位置存在",
              os.path.exists(os.path.join(root_a, "dst", "root.txt")))
        st, body, _ = c.json("POST", "/__api__/copy",
                             {"paths": ["dst/root.txt"], "dest": ""})
        check("复制文件", st == 200 and body.get("done") == 1, f"{st} {body}")
        check("复制后原位置也有",
              os.path.exists(os.path.join(root_a, "root.txt")))
        st, body, _ = c.json("POST", "/__api__/move",
                             {"paths": ["root.txt"], "dest": "资料"})
        check("不能移动到只读挂载", st == 403, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/copy",
                             {"paths": ["root.txt"], "dest": "dst"})
        check("复制重名自动加后缀",
              st in (200, 207) and os.path.exists(
                  os.path.join(root_a, "dst", "root_1.txt")), f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/search-name", {"q": "root"})
        check("全盘文件名搜索", st == 200 and any(
            r["name"].startswith("root") for r in body.get("results", [])),
            str(body)[:160])

        print("[分片上传续传]")
        st, body, _ = c.json("POST", "/__api__/init-upload",
                             {"name": "chunked.bin", "size": 20,
                              "total_chunks": 2, "relative_path": ""})
        check("初始化分片上传", st == 200 and body.get("upload_id"),
              f"{st} {body}")
        uid = body.get("upload_id", "")
        st, body, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid}&index=0", body=b"0123456789",
            headers={"Content-Type": "application/octet-stream"})
        check("上传第一片", st == 200, str(st))
        st, body, _ = c.json("POST", "/__api__/upload-status",
                             {"upload_id": uid})
        check("查询已收分片", st == 200 and body.get("received") == [0],
              f"{st} {body}")
        st, body, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid}&index=9", body=b"x",
            headers={"Content-Type": "application/octet-stream"})
        check("越界分片被拒", st == 400, str(st))
        st, body, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid}&index=1", body=b"abcdefghij",
            headers={"Content-Type": "application/octet-stream"})
        check("上传第二片", st == 200, str(st))
        st, body, _ = c.json("POST", "/__api__/complete-upload",
                             {"upload_id": uid})
        check("合并分片", st == 200, f"{st} {body}")
        got = os.path.join(root_a, "chunked.bin")
        check("续传后文件内容正确",
              os.path.exists(got) and open(got, "rb").read() == b"0123456789abcdefghij")

        print("[分片上传留在当前目录]")
        st, body, _ = c.json("POST", "/__api__/init-upload",
                             {"name": "indir.bin", "size": 20,
                              "total_chunks": 2, "chunk_size": 10,
                              "relative_path": "indir.bin",
                              "base_path": "dst"})
        uid3 = body.get("upload_id", "")
        check("初始化带当前目录的分片上传",
              st == 200 and uid3, f"{st} {body}")
        for i, part in enumerate((b"0123456789", b"abcdefghij")):
            st, _, _ = c.request(
                "POST", f"/__api__/chunk?upload_id={uid3}&index={i}",
                body=part,
                headers={"Content-Type": "application/octet-stream"})
            check(f"上传当前目录分片 {i}", st == 200, str(st))
        st, body, _ = c.json("POST", "/__api__/complete-upload",
                             {"upload_id": uid3})
        check("合并到当前目录", st == 200, f"{st} {body}")
        check("大文件没有落到共享根目录",
              os.path.exists(os.path.join(root_a, "dst", "indir.bin"))
              and not os.path.exists(os.path.join(root_a, "indir.bin")))

        print("[非法文件名提示]")
        st, body, _ = c.request(
            "POST", "/", body=b"x",
            headers={"X-File-Name": "bad:name.txt",
                     "Content-Type": "application/octet-stream"})
        err = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body)
        check("Windows 非法字符被拒绝",
              st == 400 and ("不能包含" in err or "不合法" in err),
              f"{st} {err[:100]}")
        check("非法文件没有落盘",
              not os.path.exists(os.path.join(root_a, "bad:name.txt")))


        print("[断点续传：残片与缺片]")
        st, body, _ = c.json("POST", "/__api__/init-upload",
                             {"name": "resume.bin", "size": 30,
                              "total_chunks": 3, "chunk_size": 10,
                              "relative_path": ""})
        uid2 = body.get("upload_id", "")
        check("初始化 3 片上传", st == 200 and uid2, f"{st} {body}")
        st, _, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid2}&index=0",
            body=b"a" * 10,
            headers={"Content-Type": "application/octet-stream"})
        check("上传第 0 片", st == 200, str(st))
        idx_file = os.path.join(srv.UPLOAD_TMP, "index", uid2)
        with open(idx_file, "r", encoding="utf-8") as f:
            part_dir = f.read().strip()
        check("分片暂存在目标共享目录所在盘",
              os.path.abspath(part_dir).startswith(os.path.abspath(root_a))
              and srv.STAGE_DIRNAME in part_dir, part_dir)
        with open(os.path.join(part_dir, "00000001.part"), "wb") as f:
            f.write(b"bb")          # 模拟上次中断留下的半截分片
        st, body, _ = c.json("POST", "/__api__/upload-status",
                             {"upload_id": uid2})
        check("残片被忽略", st == 200 and body.get("received") == [0],
              f"{st} {body}")
        check("残片文件已清掉",
              not os.path.exists(os.path.join(part_dir, "00000001.part")))
        st, _, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid2}&index=1",
            body=b"b" * 10,
            headers={"Content-Type": "application/octet-stream"})
        st, body, _ = c.json("POST", "/__api__/complete-upload",
                             {"upload_id": uid2})
        check("缺片时拒绝合并并报缺哪片",
              st == 409 and body.get("missing") == [2], f"{st} {body}")
        st, _, _ = c.request(
            "POST", f"/__api__/chunk?upload_id={uid2}&index=2",
            body=b"c" * 10,
            headers={"Content-Type": "application/octet-stream"})
        st, body, _ = c.json("POST", "/__api__/complete-upload",
                             {"upload_id": uid2})
        check("补齐后合并成功", st == 200, f"{st} {body}")
        out2 = os.path.join(root_a, "resume.bin")
        check("续传后大小与内容一致",
              os.path.exists(out2) and os.path.getsize(out2) == 30
              and open(out2, "rb").read() == b"a" * 10 + b"b" * 10 + b"c" * 10,
              str(os.path.getsize(out2) if os.path.exists(out2) else -1))

        print("[跨站请求防护]")
        evil = f"http://evil.example.com:{cfg.port}"
        st, body, _ = c.json("POST", "/__api__/mkdir",
                             {"name": "csrf_dir", "parent": ""},
                             headers={"Origin": evil})
        check("跨站 POST 被拒", st == 403, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/mkdir",
                             {"name": "csrf_dir", "parent": ""},
                             headers={"Origin": f"http://{HOST}:{cfg.port}"})
        check("同源 POST 放行", st == 200, f"{st} {body}")

        print("[缓存位置与清理]")
        st, body, _ = c.json("GET", "/__api__/admin/info")
        check("服务信息含缓存统计",
              st == 200 and isinstance(body.get("cache"), dict)
              and "root" in body["cache"], f"{st} {str(body)[:150]}")
        check("服务信息含 WebDAV 状态", body.get("webdav") is True, str(body.get("webdav")))
        check("服务信息含缩略图命中率",
              isinstance(body.get("thumbs"), dict)
              and "hit_rate" in body["thumbs"], f"{st} {str(body.get('thumbs'))[:100]}")
        check("缓存目录用的是配置里的位置",
              os.path.abspath(srv.TMP_ROOT) == os.path.abspath(
                  os.path.join(tmp, "cache")))
        junk = os.path.join(srv.UPLOAD_TMP, "deadbeef00")
        os.makedirs(junk, exist_ok=True)
        with open(os.path.join(junk, "x.part"), "wb") as f:
            f.write(b"junk" * 100)
        st, body, _ = c.json("POST", "/__api__/admin/clean-cache", {})
        check("管理员可清理缓存",
              st == 200 and body.get("freed", 0) >= 400, f"{st} {body}")
        check("缓存目录已清空", not os.path.exists(junk))

        print("[秒传]")
        import hashlib as _hashlib
        payload = b"0123456789abcdefghij"
        digest = _hashlib.sha256(payload).hexdigest()
        st, body, _ = c.json("POST", "/__api__/init-upload",
                             {"name": "chunked-copy.bin", "size": len(payload),
                              "total_chunks": 2, "hash": digest})
        check("相同内容秒传", st == 200 and body.get("instant") is True,
              f"{st} {body}")

        print("[登录会话]")
        st, body, _ = c.json("GET", "/__api__/admin/sessions")
        items = body.get("sessions", [])
        check("会话列表可用", st == 200 and len(items) >= 1, str(body)[:120])
        check("标记当前会话", any(s.get("current") for s in items))
        c2 = Client(cfg.port)
        c2.json("POST", "/__api__/login",
                {"username": "admin", "password": "admin123"})
        st, body, _ = c.json("GET", "/__api__/admin/sessions")
        items = body.get("sessions", [])
        check("新登录产生第二个会话", len(items) >= 2, str(len(items)))
        other = next((s for s in items if not s.get("current")), None)
        if other:
            st, body, _ = c.request("DELETE",
                                    "/__api__/admin/sessions/" + other["token_hash"])
            check("踢掉其它会话", st == 200, f"{st} {body}")
            st, body, _ = c.json("GET", "/__api__/admin/sessions")
            check("会话数减少",
                  len(body.get("sessions", [])) == len(items) - 1,
                  str(len(body.get("sessions", []))))

        print("[大目录分页]")
        st, data, _ = c.request("GET", "/bulk/")
        page = data.decode("utf-8", "replace")
        check("大目录第一页有加载更多",
              st == 200 and "加载更多" in page
              and page.count('class="file-row') <= 400, str(st))
        st, data, _ = c.request("GET", "/bulk/?offset=400")
        page2 = data.decode("utf-8", "replace")
        check("第二页能取到剩余文件",
              st == 200 and "bulk_0449.txt" in page2
              and 'id="moreBtn"' not in page2, str(st))

        print("[三语渲染]")
        import re as _re
        for lang in ("en", "vi"):
            c.cookies["ls_lang"] = lang
            for path, want in (("/", 200), ("/admin", 200), (U("/资料/"), 200),
                               (U("/投递/"), 200)):
                st, data, _ = c.request("GET", path)
                page = data.decode("utf-8", "replace")
                page = _re.sub(r"<script.*?</script>", " ", page, flags=_re.S)
                page = _re.sub(r"<style.*?</style>", " ", page, flags=_re.S)
                page = _re.sub(r'<select class="langsel".*?</select>', " ",
                               page, flags=_re.S)
                # 测试数据里的中文目录/别名不算界面文案
                for token in ("资料", "投递", "新目录", "中文.txt"):
                    page = page.replace(token, "")
                rest = _re.findall(r"[\u4e00-\u9fff]", page)
                check(f"{lang} {path} 无残留中文",
                      st == want and not rest, f"{st} {rest[:6]}")
        for lang in ("en", "vi"):
            anon = Client(cfg.port)
            anon.cookies["ls_lang"] = lang
            st, data, _ = anon.request("GET", "/login")
            page = _re.sub(r"<script.*?</script>", " ",
                           data.decode("utf-8", "replace"), flags=_re.S)
            page = _re.sub(r"<style.*?</style>", " ", page, flags=_re.S)
            page = _re.sub(r'<select class="langsel".*?</select>', " ",
                           page, flags=_re.S)
            rest = _re.findall(r"[\u4e00-\u9fff]", page)
            check(f"{lang} /login 无残留中文", st == 200 and not rest,
                  f"{st} {rest[:6]}")
        c.cookies.pop("ls_lang", None)

        print("[账号管理]")
        st, body, _ = c.json("POST", "/__api__/admin/users",
                             {"username": "bob", "password": "bob123456",
                              "role": "viewer"})
        check("新增用户", st == 200, f"{st} {body}")
        st, body, _ = c.json("GET", "/__api__/admin/users")
        bob = next((u for u in body.get("users", [])
                    if u["username"] == "bob"), None)
        check("用户出现在列表", bob is not None, str(body)[:150])
        if bob:
            st, body, _ = c.json("POST", f"/__api__/admin/users/{bob['id']}/name",
                                 {"name": "bobby"})
            check("重命名用户", st == 200, f"{st} {body}")
            st, body, _ = c.json("GET", "/__api__/admin/users")
            check("改后的名字出现在列表",
                  any(u["username"] == "bobby" for u in body.get("users", [])),
                  str(body)[:150])
            st, body, _ = c.json(
                "POST", f"/__api__/admin/users/{bob['id']}/password",
                {"password": "newpass123"})
            check("管理员重置密码", st == 200, f"{st} {body}")
            c3 = Client(cfg.port)
            st, body, _ = c3.json("POST", "/__api__/login",
                                  {"username": "bobby",
                                   "password": "newpass123"})
            check("新密码可登录", st == 200, str(st))

        print("[回收站]")
        st, body, _ = c.json("POST", "/__api__/delete", {"path": "root.txt"})
        check("删除返回回收站 id", st == 200 and body.get("trash_id"),
              f"{st} {body}")
        check("原文件已移走", not os.path.exists(os.path.join(root_a, "root.txt")))
        st, body, _ = c.json("GET", "/__api__/admin/trash")
        items = body.get("items", [])
        check("回收站能列出项目", st == 200 and len(items) == 1, f"{st} {body}")
        tid = items[0]["id"] if items else ""
        st, body, _ = c.json("POST", "/__api__/admin/trash/restore", {"id": tid})
        check("恢复成功", st == 200, f"{st} {body}")
        check("文件已回到原处",
              os.path.exists(os.path.join(root_a, "root.txt")))

        c.json("POST", "/__api__/delete", {"path": "root.txt"})
        st, body, _ = c.json("GET", "/__api__/admin/trash")
        tid = (body.get("items") or [{}])[0].get("id", "")
        st, body, _ = c.request("DELETE", f"/__api__/admin/trash/{tid}")
        check("永久删除", st == 200, str(st))
        st, body, _ = c.json("GET", "/__api__/admin/trash")
        check("回收站已清空该项", st == 200 and not body.get("items"), str(body))

        st, body, _ = c.json("POST", "/__api__/admin/trash/empty")
        check("清空回收站接口可用", st == 200, f"{st} {body}")

        print("[角色与个人回收站]")
        users_db.create_user("sviewer", "view1234", "viewer")
        vc = Client(cfg.port)
        st, body, _ = vc.json("POST", "/__api__/login",
                              {"username": "sviewer", "password": "view1234"})
        check("viewer 登录", st == 200, str(st))
        st, body, _ = vc.request("POST", "/", body=b"viewer-data",
                                 headers={"X-File-Name": "vtest.txt"})
        check("viewer 不能上传", st == 403, f"{st} {body[:80]}")
        st, body, _ = c.request("POST", "/", body=b"owner-data",
                                headers={"X-File-Name": "vtest.txt"})
        check("admin 上传成功", st == 200, f"{st} {body[:80]}")

        users_db.create_user("seditor", "edit1234", "editor")
        ec = Client(cfg.port)
        st, body, _ = ec.json("POST", "/__api__/login",
                              {"username": "seditor", "password": "edit1234"})
        check("editor 登录", st == 200, str(st))
        st, body, _ = ec.request("POST", "/", body=b"editor-data",
                                 headers={"X-File-Name": "etest.txt"})
        check("editor 可以上传", st == 200, f"{st} {body[:80]}")

        admin_id = next(u["id"] for u in users_db.list_users()
                        if u["username"] == "admin")
        st, body, _ = c.json("POST", f"/__api__/admin/users/{admin_id}/role",
                             {"role": "viewer"})
        check("管理员不能降级自己", st == 400, f"{st} {body}")
        st, body, _ = c.json("GET", "/version.json")
        check("版本接口可访问", st == 200 and body.get("version") == VERSION,
              f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/delete", {"path": "vtest.txt"})
        check("admin 删除进回收站", st == 200 and body.get("trash_id"),
              f"{st} {body}")
        owner_tid = body.get("trash_id", "")
        st, body, _ = vc.json("GET", "/__api__/trash")
        check("viewer 看不到别人的回收站", st == 200 and not body.get("items"),
              str(body)[:120])
        st, body, _ = vc.json("POST", "/__api__/trash/restore",
                              {"id": owner_tid})
        check("viewer 不能恢复别人的文件", st == 403, f"{st} {body}")
        st, body, _ = c.json("POST", "/__api__/trash/restore",
                             {"id": owner_tid})
        check("admin 能恢复自己的文件", st == 200, f"{st} {body}")

        print("[分享密码与海报]")
        st, body, _ = c.json("POST", "/__api__/share-create",
                             {"path": "vtest.txt", "ttl": 0,
                              "password": "pw123456", "max_downloads": 0})
        check("创建带密码分享", st == 200 and body.get("token"),
              f"{st} {body}")
        tok = body.get("token", "")
        if tok:
            st, data, hdr = c.request(
                "GET", f"/__share__/{tok}/poster.png?pwd=pw123456")
            check("owner 可下载海报", st == 200
                  and hdr.get("content-type", "").startswith("image/png")
                  and data[:8] == b"\x89PNG\r\n\x1a\n",
                  f"{st} {hdr.get('content-type')}")
            anon = Client(cfg.port)
            st, data, _ = anon.request("GET", f"/__share__/{tok}/poster.png")
            check("匿名不能下载加密分享海报", st == 401, str(st))
            st, data, _ = c.request("GET", f"/__share__/{tok}/")
            check("加密分享需要密码", st == 401, str(st))

        print("[前端语言表]")
        c.cookies["ls_lang"] = "en"
        print("    debug cookies:", c.cookies)
        st, data, _ = c.request("GET", U("/资料/"))
        page = data.decode("utf-8", "replace")
        check("英文页注入 I18N 表", "const I18N={" in page
              and "Trash is empty" in page, str(st))
        c.cookies.pop("ls_lang", None)

        print("[三语]")
        c.cookies["ls_lang"] = "en"
        st, data, _ = c.request("GET", "/")
        page = data.decode("utf-8", "replace")
        check("英文首页", st == 200 and "Shared locations" in page
              and "共享位置" not in page, str(st))
        st, data, _ = c.request("GET", U("/资料/"))
        page = data.decode("utf-8", "replace")
        check("英文目录页", st == 200 and "Refresh" in page, str(st))
        st, data, _ = c.request("GET", "/admin")
        check("英文后台", st == 200 and "Users" in data.decode(), str(st))
        st, body, _ = c.json("POST", "/__api__/delete", {"path": "不存在.txt"})
        check("英文错误消息", st in (403, 404) and body.get("error")
              and not any("\u4e00" <= ch <= "\u9fff" for ch in body["error"]),
              f"{st} {body}")
        st, body, _ = c.request("GET", "/__lang__/vi")
        check("语言切换重定向", st == 302, str(st))
        c.cookies["ls_lang"] = "vi"
        st, data, _ = c.request("GET", "/admin")
        check("越南语后台", st == 200 and "Người dùng" in data.decode(), str(st))
        c.cookies.pop("ls_lang", None)
    finally:
        stop_server(httpd)
        time.sleep(0.1)


def run_upload(client, payload, name):
    import urllib.parse
    h = {"X-File-Name": urllib.parse.quote(name),
         "Content-Type": "application/octet-stream"}
    return client.request("POST", "/", body=payload, headers=h)


def run_webdav():
    """WebDAV：OPTIONS / PROPFIND / PUT / GET / LOCK / MKCOL / MOVE / DELETE。"""
    import base64

    tmp = tempfile.mkdtemp(prefix="lanshare_dav_")
    root = os.path.join(tmp, "davshare")
    ro = os.path.join(tmp, "davro")
    os.makedirs(root)
    os.makedirs(ro)
    with open(os.path.join(root, "hello.txt"), "wb") as f:
        f.write(b"dav hello")

    cfg = Config()
    cfg.temp_dir = os.path.join(tmp, "cache")
    cfg.share_dir = root
    cfg.port = 8893
    cfg.use_mdns = False
    cfg.mounts = [
        {"alias": "davshare", "path": root, "mode": "rw"},
        {"alias": "davro", "path": ro, "mode": "ro"},
    ]
    users_db = UserDB(os.path.join(tmp, "users.db"))
    shares = ShareManager(os.path.join(tmp, "shares.json"))
    trash = Trash(os.path.join(tmp, "trash"), days=30, max_mb=5)
    httpd = create_server(cfg, queue.Queue(), AuditLog(enabled=False),
                          users_db, shares, mounts=None, trash=trash)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.3)

    users_db.ensure_admin("admin", "admin123")
    auth = "Basic " + base64.b64encode(b"admin:admin123").decode()
    bad = "Basic " + base64.b64encode(b"admin:nope").decode()

    c = http.client.HTTPConnection(HOST, cfg.port, timeout=10)

    def req(method, path, body=None, headers=None):
        h = dict(headers or {})
        h.setdefault("Authorization", auth)
        if body is not None:
            h["Content-Length"] = str(len(body))
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        return r.status, data, dict((k.lower(), v) for k, v in r.getheaders())

    try:
        print("[WebDAV]")
        st, data, hdr = req("OPTIONS", "/dav/")
        check("DAV OPTIONS", st == 200 and "1,2" in hdr.get("dav", "")
              and "PROPFIND" in hdr.get("allow", ""), f"{st} {hdr.get('dav')}")

        st, data, hdr = req("OPTIONS", "/dav/", headers={"Authorization": bad})
        check("错误密码 OPTIONS 不拦",
              st == 200, str(st))

        st, data, hdr = req("PROPFIND", "/dav/hello.txt",
                            headers={"Authorization": bad})
        check("错误密码 PROPFIND 401",
              st == 401 and "basic" in hdr.get("www-authenticate", "").lower(),
              str(st))

        st, data, hdr = req("PROPFIND", "/dav/", headers={"Depth": "1"})
        body = data.decode("utf-8", "replace")
        check("PROPFIND 根列出挂载",
              st == 207 and "davshare" in body and "davro" in body,
              f"{st} {body[:200]}")

        st, data, hdr = req("PROPFIND", "/dav/davshare/", headers={"Depth": "1"})
        body = data.decode("utf-8", "replace")
        check("PROPFIND 目录列出文件",
              st == 207 and "hello.txt" in body
              and "getcontentlength" in body and "getetag" in body,
              f"{st} {body[:200]}")

        st, data, hdr = req("GET", "/dav/davshare/hello.txt")
        check("DAV 下载", st == 200 and data == b"dav hello", str(st))
        check("DAV ETag", bool(hdr.get("etag")), str(hdr.get("etag")))
        st, data, hdr = req("GET", "/dav/davshare/hello.txt",
                            headers={"Range": "bytes=0-2"})
        check("DAV Range 206",
              st == 206 and data == b"dav"
              and hdr.get("content-range", "").startswith("bytes 0-2/"),
              f"{st} {hdr.get('content-range')} {data!r}")

        users_db.create_user("viewer1", "secret123", "viewer")
        vauth = "Basic " + base64.b64encode(b"viewer1:secret123").decode()
        st, data, hdr = req("GET", "/dav/davshare/hello.txt",
                            headers={"Authorization": vauth})
        check("DAV 只读账号可下载", st == 200 and data == b"dav hello", str(st))
        st, data, hdr = req("PUT", "/dav/davshare/viewer.txt", body=b"x",
                            headers={"Authorization": vauth})
        check("DAV 只读账号拒绝写入", st == 403, str(st))

        st, data, hdr = req("LOCK", "/dav/davshare/hello.txt", body=b"")
        check("LOCK 返回令牌", st == 200 and "lock-token" in hdr,
              f"{st} {hdr}")
        lock_token = (hdr.get("lock-token") or "").strip("<>")
        st, data, hdr = req("PUT", "/dav/davshare/hello.txt", body=b"hacked")
        check("被锁文件拒绝无令牌写入", st == 423, str(st))
        st, data, hdr = req("PUT", "/dav/davshare/hello.txt", body=b"ok",
                            headers={"If": f"(<{lock_token}>)"})
        check("带锁令牌可写入", st in (204, 201), str(st))
        st, data, hdr = req("UNLOCK", "/dav/davshare/hello.txt",
                            headers={"Lock-Token": f"<{lock_token}>"})
        check("UNLOCK 解锁", st == 204, str(st))
        st, data, hdr = req("PUT", "/dav/davshare/hello.txt",
                            body=b"dav hello")
        check("解锁后可正常写入", st in (204, 201), str(st))

        st, data, hdr = req("PUT", "/dav/davshare/new.txt", body=b"put content")
        check("PUT 新建文件", st == 201, str(st))
        check("PUT 落盘",
              os.path.exists(os.path.join(root, "new.txt")))

        st, data, hdr = req("MKCOL", "/dav/davshare/sub/")
        check("MKCOL 新建目录", st == 201, str(st))
        check("MKCOL 落盘", os.path.isdir(os.path.join(root, "sub")))

        st, data, hdr = req("MOVE", "/dav/davshare/new.txt",
                            headers={"Destination":
                                     f"http://{HOST}:{cfg.port}/dav/davshare/sub/new.txt"})
        check("MOVE 移动", st == 201, str(st))
        check("MOVE 结果",
              os.path.exists(os.path.join(root, "sub", "new.txt")))

        st, data, hdr = req("COPY", "/dav/davshare/sub/new.txt",
                            headers={"Destination":
                                     f"http://{HOST}:{cfg.port}/dav/davshare/copy.txt"})
        check("COPY 复制", st == 201, str(st))

        st, data, hdr = req("PUT", "/dav/davro/x.txt", body=b"x")
        check("只读挂载拒绝 PUT", st == 403, str(st))

        st, data, hdr = req("DELETE", "/dav/davshare/copy.txt")
        check("DAV 删除", st == 204,
              str(st) + " " + data[:200].decode("utf-8", "replace"))
        check("删除进回收站",
              not os.path.exists(os.path.join(root, "copy.txt"))
              and trash.stats()["count"] >= 1, str(trash.stats()))
        blob = b"x" * (2 * 1024 * 1024)
        st, data, hdr = req("PUT", "/dav/davshare/stream.bin", body=blob)
        check("DAV 大文件流式写入",
              st in (201, 204) and os.path.getsize(
                  os.path.join(root, "stream.bin")) == len(blob), str(st))
    finally:
        stop_server(httpd)
        time.sleep(0.1)


def run_guest_mode():
    """关闭"需要登录"后：访客可浏览下载，但不能写、不能进后台。"""
    tmp = tempfile.mkdtemp(prefix="lanshare_guest_")
    root = os.path.join(tmp, "share")
    os.makedirs(root)
    with open(os.path.join(root, "public.txt"), "wb") as f:
        f.write(b"public file")

    cfg = Config()
    cfg.temp_dir = os.path.join(tmp, "cache")
    cfg.share_dir = root
    cfg.port = 8895
    cfg.use_mdns = False
    cfg.mounts = [{"alias": "", "path": root, "mode": "rw"}]
    cfg.require_login = False
    users_db = UserDB(os.path.join(tmp, "users.db"))
    users_db.ensure_admin("admin", "admin123")
    httpd = create_server(cfg, queue.Queue(), AuditLog(enabled=False),
                          users_db, ShareManager(os.path.join(tmp, "s.json")),
                          trash=Trash(os.path.join(tmp, "trash")))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.3)

    try:
        print("[访客模式]")
        g = Client(cfg.port)
        st, data, ghdr = g.request("GET", "/")
        guest_etag = ghdr.get("etag", "")
        page = data.decode("utf-8", "replace")
        check("访客可直接浏览", st == 200 and "public.txt" in page, str(st))
        check("访客页面显示登录入口", "/login" in page)
        st, data, _ = g.request("GET", "/public.txt")
        check("访客可直接下载", st == 200 and data == b"public file", str(st))
        st, body, _ = g.json("POST", "/__api__/search-name", {"q": "public"})
        check("访客可全盘搜名字",
              st == 200 and any(r["name"] == "public.txt"
                                for r in body.get("results", [])), str(st))
        st, body, _ = g.json("POST", "/", body=None)
        st, data, _ = g.request(
            "POST", "/", body=b"x",
            headers={"X-File-Name": "g.txt",
                     "Content-Type": "application/octet-stream"})
        check("访客不能上传", st == 401, str(st))
        st, data, _ = g.request("GET", "/admin")
        check("访客进不了后台", st == 401, str(st))
        st, data, _ = g.request("GET", "/login")
        check("访客能打开登录页",
              st == 200 and "auth-card" in data.decode(), str(st))

        c = Client(cfg.port)
        st, body, _ = c.json("POST", "/__api__/login",
                             {"username": "admin", "password": "admin123"})
        check("访客模式仍可登录", st == 200, str(st))
        st, data, _ = c.request("GET", "/")
        check("登录后恢复完整界面",
              st == 200 and 'id="dropZone"' in data.decode(), str(st))
        st, data, hdr = c.request(
            "GET", "/", headers={"If-None-Match": guest_etag})
        check("登录后不复用访客缓存页",
              bool(guest_etag) and st == 200
              and 'id="dropZone"' in data.decode(), f"{st} {guest_etag}")
        dev = Client(cfg.port)
        st, body, _ = dev.json("POST", "/__api__/login",
                               {"username": "admin", "password": "admin123",
                                "device": "书房电脑"})
        check("登录可带设备名", st == 200, str(st))
        st, data, _ = dev.request("GET", "/")
        check("页面显示设备名",
              'data-device="书房电脑"' in data.decode())
        st, body, _ = dev.json("POST", "/__api__/device-name",
                               {"name": "客厅 iPad"})
        check("设备改名", st == 200, str(st))
        st, data, _ = dev.request("GET", "/")
        check("改名后页面更新",
              'data-device="客厅 iPad"' in data.decode())
        st, body, _ = c.json("GET", "/__api__/admin/sessions")
        check("会话列表含设备名",
              st == 200 and any(x.get("device") == "客厅 iPad"
                                for x in body.get("sessions", [])), str(st))
        st, data, _ = c.request("GET", "/__lang__/en")
        st, data, _ = c.request("GET", "/")
        page_en = data.decode()
        check("语言切换立即生效",
              "Upload files" in page_en and 'lang="en"' in page_en, str(st))
        st, data, _ = c.request("GET", "/")
        check("首页有附近设备入口", st == 200 and 'id="nearbyBtn"' in data.decode(), str(st))
        st, body, _ = c.json("GET", "/__api__/nearby")
        check("附近设备接口可用", st == 200 and "peers" in body, str(st))
        st, body, _ = c.json("POST", "/__api__/nearby/add",
                              {"url": "192.0.2.10:9999", "name": "smoke-dev"})
        check("手动添加跨网段设备", st == 200 and body.get("url", "").startswith(
            "http://192.0.2.10:9999"), str(st))
        st, body, _ = c.json("GET", "/__api__/nearby")
        recent = body.get("recent", [])
        check("手动设备出现在最近设备",
              st == 200 and any("192.0.2.10" in str(p.get("url", "")) for p in recent),
              str(st))

        st, data, _ = c.request("GET", "/manual")
        man = data.decode()
        check("使用说明书可访问", st == 200 and 'id="manualNav"' in man
              and any(t in man for t in ("快速开始", "Quick start", "Bắt đầu nhanh")), str(st))
        st, data, _ = c.request("GET", "/__offline__")
        check("离线页可访问", st == 200 and "当前离线" in data.decode(), str(st))
        st, data, _ = c.request("GET", "/sw.js")
        sw = data.decode()
        check("Service Worker v6", st == 200 and "lanshare-v6" in sw, str(st))
        check("SW 预缓存离线页", "/__offline__" in sw)
        check("SW 跳过健康检查", 'url.pathname === "/healthz"' in sw)
    finally:
        stop_server(httpd)
        time.sleep(0.1)


if __name__ == "__main__":
    raise SystemExit(main())
