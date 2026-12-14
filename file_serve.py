"""文件下载：Range、零拷贝发送、限速与统计。

从 server.py 抽出来，handler 只负责路由；这样下载逻辑可以单独测试。
"""
import os
import time
from email.utils import formatdate, parsedate_to_datetime

from utils import parse_range

STREAM_CHUNK = 1024 * 1024


def pump(handler, f, length, ip):
    """发送文件内容：无限速且非 TLS 时优先 os.sendfile 零拷贝。"""
    base = 0
    sent = 0
    if (not getattr(handler, "_tls_active", False)
            and not handler.cfg.rate_limit_mbps
            and not handler.cfg.rate_night_mbps
            and hasattr(os, "sendfile")):
        try:
            handler.wfile.flush()
            sock = handler.connection.fileno()
            src = f.fileno()
            base = f.tell()
            while sent < length:
                n = os.sendfile(sock, src, base + sent, length - sent)
                if not n:
                    break
                sent += n
            handler.metrics.inc("bytes_served", sent)
            if sent >= length:
                return
            f.seek(base + sent)
            length -= sent
        except OSError:
            try:
                f.seek(base + sent)
            except Exception:
                return
            length -= sent
    remaining = length
    while remaining > 0:
        data = f.read(min(STREAM_CHUNK, remaining))
        if not data:
            break
        wait = handler.rate_limiter.wait_seconds(handler._rate_key(), len(data))
        if wait > 0:
            time.sleep(wait)
        try:
            handler.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        handler.metrics.inc("bytes_served", len(data))
        remaining -= len(data)


def serve_file(handler, local, url_path, session, head_only=False):
    """返回 True 表示已处理（含 416/304），False 表示文件不存在。"""
    try:
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | \
            getattr(os, "O_SEQUENTIAL", 0)
        fd = os.open(local, flags)
        f = os.fdopen(fd, "rb", buffering=0)
    except OSError:
        handler.send_error(404)
        return True
    try:
        fs = os.fstat(f.fileno())
        size = fs.st_size
        rng = parse_range(handler.headers.get("Range", ""), size)
        ctype = handler.guess_type(local)
        ip = handler._client_ip()
        etag = f'"{fs.st_mtime_ns}-{size}"'
        lastmod = formatdate(fs.st_mtime, usegmt=True)

        def cond_headers():
            handler.send_header("ETag", etag)
            handler.send_header("Last-Modified", lastmod)
            handler.send_header("Cache-Control",
                                "private, max-age=0, must-revalidate")

        # If-Range 不匹配 -> 忽略 Range，返回完整文件（避免拼接错内容）
        if rng and handler.headers.get("If-Range"):
            if_range = handler.headers.get("If-Range").strip()
            if if_range not in (etag, lastmod):
                rng = None

        inm = handler.headers.get("If-None-Match")
        ims = handler.headers.get("If-Modified-Since")
        not_modified = False
        if inm:
            not_modified = etag in [x.strip() for x in inm.split(",")]
        elif ims:
            try:
                not_modified = fs.st_mtime <= parsedate_to_datetime(
                    ims).timestamp()
            except (TypeError, ValueError, OverflowError):
                not_modified = False
        if not_modified:
            handler.send_response(304)
            cond_headers()
            handler.send_header("Content-Length", "0")
            handler.end_headers()
            return True

        if rng == "invalid":
            handler.send_response(416)
            handler.send_header("Content-Range", f"bytes */{size}")
            handler.send_header("Content-Length", "0")
            handler.end_headers()
            return True
        if rng:
            start, end = rng
            length = end - start + 1
            handler.send_response(206)
            handler.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            handler.send_header("Content-Length", str(length))
            handler.send_header("Accept-Ranges", "bytes")
            cond_headers()
            handler.send_header("Content-Type", ctype)
            handler.end_headers()
            f.seek(start)
            if not head_only:
                pump(handler, f, length, ip)
        else:
            handler.send_response(200)
            handler.send_header("Content-Type", ctype)
            handler.send_header("Content-Length", str(size))
            handler.send_header("Accept-Ranges", "bytes")
            cond_headers()
            handler.end_headers()
            if not head_only:
                pump(handler, f, size, ip)
        handler.metrics.inc("downloads_total")
        if handler.cfg.audit_reads:
            handler.audit.write(ip, "download", url_path,
                                user=session["username"])
        return True
    finally:
        f.close()
