"""图片缩略图生成与缓存。

* 同一张图并发生成时用键级锁，避免多个请求同时解码/写同一个文件；
* 先写临时文件再原子替换，客户端不会读到半张图；
* 支持 EXIF 方向（手机照片）与透明通道。
"""
import hashlib
import os
import threading

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    ImageOps = None

IMAGE_EXTS = {"jpg", "jpeg", "png", "gif", "webp", "bmp"}
MAX_PIXELS = 40_000_000  # 拒绝解压炸弹


class ThumbnailCache:
    def __init__(self, cache_dir: str, size: int = 200):
        self.cache_dir = cache_dir
        self.size = size
        os.makedirs(cache_dir, exist_ok=True)
        self._locks = {}
        self._stats = {"requests": 0, "hits": 0, "generated": 0,
                       "failures": 0, "skipped": 0}
        self._stats_lock = threading.Lock()

    def _bump(self, key):
        with self._stats_lock:
            self._stats[key] = self._stats.get(key, 0) + 1

    def snapshot(self):
        """缩略图缓存计数与命中率（只统计支持的图片请求）。"""
        with self._stats_lock:
            out = dict(self._stats)
        req = out["requests"]
        out["hit_rate"] = round(out["hits"] * 100.0 / req, 1) if req else 0.0
        return out

    def _key(self, fullpath, size=None):
        try:
            st = os.stat(fullpath)
        except OSError:
            return ""
        sig = f"{fullpath}:{st.st_mtime_ns}:{st.st_size}:{size or self.size}"
        return hashlib.sha256(sig.encode("utf-8", "surrogatepass")).hexdigest()[:32]

    def _lock_for(self, key):
        lock = self._locks.get(key)
        if lock is None:
            lock = self._locks[key] = threading.Lock()
        return lock

    def get_or_create(self, fullpath, size=None):
        if not HAS_PIL:
            self._bump("skipped")
            return None
        ext = fullpath.rsplit(".", 1)[-1].lower() if "." in fullpath else ""
        if ext not in IMAGE_EXTS:
            self._bump("skipped")
            return None
        size = max(64, min(int(size or self.size), 800))
        key = self._key(fullpath, size)
        if not key:
            self._bump("skipped")
            return None
        self._bump("requests")
        out = os.path.join(self.cache_dir, key + ".jpg")
        if os.path.exists(out):
            self._bump("hits")
            return out
        lock = self._lock_for(key)
        if not lock.acquire(blocking=False):
            # 别的请求正在生成：等它写完再判断
            lock.acquire()
            lock.release()
            if os.path.exists(out):
                self._bump("hits")
                return out
            self._bump("failures")
            return None
        tmp = ""
        try:
            if os.path.exists(out):
                self._bump("hits")
                return out
            with Image.open(fullpath) as img:
                if img.width * img.height > MAX_PIXELS:
                    self._bump("skipped")
                    return None
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                img.thumbnail((size, size))
                tmp = f"{out}.{threading.get_ident()}.tmp"
                img.save(tmp, "JPEG", quality=82, optimize=True)
            os.replace(tmp, out)
            self._bump("generated")
            return out
        except Exception:
            self._bump("failures")
            return None
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            if len(self._locks) > 4096:
                for k in [k for k, v in self._locks.items() if not v.locked()]:
                    self._locks.pop(k, None)
            lock.release()
