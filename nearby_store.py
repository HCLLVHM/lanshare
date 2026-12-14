"""最近发现的局域网设备，供网页端展示离线记录。"""
from __future__ import annotations

import json
import os
import threading
import time

from paths import data_path


class NearbyStore:
    def __init__(self, path: str | None = None):
        self.path = path or data_path("nearby.json")
        self._lock = threading.Lock()
        self._items: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self._items = {str(k): v for k, v in data.items()
                               if isinstance(v, dict)}
        except (OSError, ValueError):
            self._items = {}

    def _save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._items, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def remember(self, peers: list[dict]) -> None:
        now = int(time.time())
        with self._lock:
            for p in peers:
                if p.get("self"):
                    continue
                url = str(p.get("url") or "")
                if not url:
                    continue
                name = str(p.get("name") or "").strip()
                if not name or name.lower() == "none":
                    name = str(p.get("host") or "LanShare")
                self._items[url] = {
                    "name": name[:64],
                    "url": url,
                    "version": str(p.get("version") or ""),
                    "last_seen": now,
                }
            now2 = time.time()
            stale = [k for k, v in self._items.items()
                     if now2 - float(v.get("last_seen") or 0) > 90 * 86400]
            for k in stale:
                self._items.pop(k, None)
            if len(self._items) > 100:
                keep = sorted(self._items.items(),
                              key=lambda kv: kv[1].get("last_seen", 0),
                              reverse=True)[:100]
                self._items = dict(keep)
            self._save()

    def recent(self, exclude: set[str] | None = None, limit: int = 8) -> list[dict]:
        exclude = exclude or set()
        with self._lock:
            rows = [dict(v) for k, v in self._items.items() if k not in exclude]
        rows.sort(key=lambda x: x.get("last_seen", 0), reverse=True)
        return rows[:max(1, min(int(limit or 8), 20))]

    def clear(self) -> None:
        with self._lock:
            self._items = {}
            self._save()
