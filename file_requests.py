"""文件请求箱：生成一个只允许上传的链接，供没有账号的人向指定目录投递文件。"""
from __future__ import annotations

import os
import secrets
import threading
import time
import json
from typing import Any

from paths import data_path


class FileRequests:
    def __init__(self, path: str | None = None):
        self.path = path or data_path("requests.json")
        self._lock = threading.RLock()
        self._items: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._items = data
        except (OSError, ValueError):
            self._items = {}

    def _save(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._items, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    @staticmethod
    def _expired(info: dict[str, Any]) -> bool:
        exp = float(info.get("expires") or 0)
        return bool(exp) and exp < time.time()

    def create(self, path: str, title: str = "", ttl_hours: int = 24,
               max_mb: int = 2048) -> dict[str, Any]:
        token = secrets.token_urlsafe(18)
        now = time.time()
        info = {
            "token": token,
            "path": path.strip("/"),
            "title": (title or "").strip()[:80],
            "created": now,
            "expires": now + max(1, ttl_hours) * 3600 if ttl_hours else 0,
            "max_mb": max(1, min(int(max_mb or 2048), 65536)),
            "uploads": 0,
            "bytes": 0,
            "last_at": 0,
        }
        with self._lock:
            self._items[token] = info
            self._save()
        return dict(info)

    def get(self, token: str) -> dict[str, Any] | None:
        with self._lock:
            info = self._items.get(token)
            if not info or self._expired(info):
                return None
            return dict(info)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = [dict(v) for v in self._items.values() if not self._expired(v)]
        return sorted(rows, key=lambda x: x.get("created", 0), reverse=True)

    def delete(self, token: str) -> bool:
        with self._lock:
            if token in self._items:
                del self._items[token]
                self._save()
                return True
        return False

    def record(self, token: str, size: int) -> None:
        with self._lock:
            info = self._items.get(token)
            if info:
                info["uploads"] = int(info.get("uploads") or 0) + 1
                info["bytes"] = int(info.get("bytes") or 0) + int(size)
                info["last_at"] = time.time()
                self._save()
