"""临时分享链接：token → 路径 + 过期 + 可选密码 + 下载次数。

改动要点：
* 密码不再明文落盘，改成 PBKDF2 哈希（旧 shares.json 里的明文密码在加载时
  自动迁移成哈希）；
* 所有读写都在锁内完成，``list`` 返回的是副本，避免调用方改到内部状态；
* 下载计数只在内存里累加、按 5 秒去抖写盘，避免每下载一个分片就同步写一次
  JSON（原先是每个 Range 请求都写）。
"""
import hashlib
import hmac
import json
import os
import secrets
import threading

from paths import data_path
import time

_PBKDF2_ROUNDS = 120_000
_SAVE_DEBOUNCE = 5.0


def _hash_password(password: str, salt: str = "") -> tuple:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), _PBKDF2_ROUNDS)
    return salt, digest.hex()


class ShareManager:
    _PUBLIC_FIELDS = ("path", "expires", "max_downloads", "downloads",
                      "max_views", "views",
                      "owner", "created", "last_at", "last_ip", "accesses",
                      "allow", "allow_ips")

    def __init__(self, path=None):
        path = path or data_path("shares.json")
        self.path = path
        self._lock = threading.Lock()
        self._data = {}
        self._last_save = 0.0
        self._load()

    # ---------- 持久化 ----------
    def _load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return
        migrated = False
        data = {t: i for t, i in data.items() if isinstance(i, dict) and t}
        for info in data.values():
            info.setdefault("downloads", 0)
            info.setdefault("max_downloads", 0)
            info.setdefault("views", 0)
            info.setdefault("max_views", 0)
            info.setdefault("owner", "")
            info.setdefault("created", time.time())
            info.setdefault("last_at", 0)
            info.setdefault("last_ip", "")
            info.setdefault("accesses", 0)
            plain = info.pop("password", "")
            if plain and not info.get("password_hash"):
                info["salt"], info["password_hash"] = _hash_password(plain)
                migrated = True
        self._data = data
        if migrated:
            self._save(force=True)

    def _save(self, force=False):
        now = time.time()
        if not force and now - self._last_save < _SAVE_DEBOUNCE:
            return
        self._last_save = now
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass

    # ---------- 内部 ----------
    @staticmethod
    def _public(token: str, info: dict) -> dict:
        out = {"token": token}
        for k in ShareManager._PUBLIC_FIELDS:
            out[k] = info.get(k)
        out["has_password"] = bool(info.get("password_hash"))
        if out["max_downloads"]:
            out["remaining"] = max(0, out["max_downloads"] - out["downloads"])
        if out["max_views"]:
            out["remaining_views"] = max(0, out["max_views"] - out["views"])
        out["permanent"] = not info.get("expires")
        out["once"] = int(info.get("max_downloads") or 0) == 1
        return out

    def _expired(self, info) -> bool:
        exp = float(info.get("expires") or 0)
        # expires == 0 表示永久有效
        return bool(exp) and exp < time.time()

    # ---------- 对外 ----------
    def create(self, path: str, ttl_seconds: int, password: str = "",
               max_downloads: int = 0, owner: str = "",
               allow: str = "any", allow_ips: str = "",
               max_views: int = 0) -> dict:
        token = secrets.token_urlsafe(16)
        allow = allow if allow in ("any", "lan", "ip") else "any"
        info = {
            "path": path,
            "expires": (time.time() + max(1, int(ttl_seconds))
                        if int(ttl_seconds) > 0 else 0),
            "max_downloads": max(0, int(max_downloads or 0)),
            "downloads": 0,
            "max_views": max(0, int(max_views or 0)),
            "views": 0,
            "owner": owner,
            "created": time.time(),
            "last_at": 0,
            "last_ip": "",
            "accesses": 0,
            "allow": allow,
            "allow_ips": (allow_ips or "")[:512],
        }
        if password:
            info["salt"], info["password_hash"] = _hash_password(password)
        with self._lock:
            self._data[token] = info
            self._save(force=True)
        return self._public(token, info)

    def get(self, token: str):
        if not token:
            return None
        with self._lock:
            info = self._data.get(token)
            if not info:
                return None
            if self._expired(info):
                self._data.pop(token, None)
                self._save(force=True)
                return None
            return dict(info)

    def mark_access(self, token: str, ip: str = ""):
        """记录一次访问（时间 / IP / 次数），用于分享统计。"""
        with self._lock:
            info = self._data.get(token)
            if not info:
                return
            info["last_at"] = int(time.time())
            info["last_ip"] = ip
            info["accesses"] = int(info.get("accesses") or 0) + 1
            self._save()

    def verify_password(self, token: str, password: str) -> bool:
        info = self.get(token)
        if not info:
            return False
        if not info.get("password_hash"):
            return True
        if not password:
            return False
        _, digest = _hash_password(password, info.get("salt", ""))
        return hmac.compare_digest(digest, info["password_hash"])

    def consume(self, token: str):
        """占用一次下载额度；额度用尽/过期返回 None。"""
        with self._lock:
            info = self._data.get(token)
            if not info:
                return None
            if self._expired(info):
                self._data.pop(token, None)
                self._save(force=True)
                return None
            limit = int(info.get("max_downloads") or 0)
            if limit and int(info.get("downloads") or 0) >= limit:
                return None
            info["downloads"] = int(info.get("downloads") or 0) + 1
            snapshot = dict(info)
            self._save()
        return snapshot

    def consume_view(self, token: str):
        """占用一次查看额度（打开分享目录/落地页）；用尽/过期返回 None。"""
        with self._lock:
            info = self._data.get(token)
            if not info:
                return None
            if self._expired(info):
                self._data.pop(token, None)
                self._save(force=True)
                return None
            limit = int(info.get("max_views") or 0)
            if limit and int(info.get("views") or 0) >= limit:
                return None
            info["views"] = int(info.get("views") or 0) + 1
            snapshot = dict(info)
            self._save()
        return snapshot

    def set_password(self, token: str, password: str = "") -> bool:
        """批量改/清除分享密码；token 不存在返回 False。"""
        with self._lock:
            info = self._data.get(token)
            if not info:
                return False
            if password:
                info["salt"], info["password_hash"] = _hash_password(password)
            else:
                info.pop("salt", None)
                info.pop("password_hash", None)
            self._data[token] = info
            self._save(force=True)
            return True

    def delete(self, token: str):
        with self._lock:
            if self._data.pop(token, None) is not None:
                self._save(force=True)

    def list(self, owner=None):
        now = time.time()
        with self._lock:
            dead = [t for t, i in self._data.items()
                    if i.get("expires") and float(i["expires"]) < now]
            for t in dead:
                self._data.pop(t, None)
            if dead:
                self._save(force=True)
            out = [self._public(t, i) for t, i in self._data.items()
                   if not owner or i.get("owner") == owner]
        out.sort(key=lambda x: x["created"], reverse=True)
        return out

    def purge_expired(self) -> int:
        now = time.time()
        with self._lock:
            dead = [t for t, i in self._data.items()
                    if i.get("expires") and float(i["expires"]) < now]
            for t in dead:
                self._data.pop(t, None)
            if dead:
                self._save(force=True)
        return len(dead)
