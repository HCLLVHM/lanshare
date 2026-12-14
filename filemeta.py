"""文件标签与备注：按虚拟路径保存一份轻量元数据（JSON）。"""
import json
import os
import threading
import time

from paths import data_path

MAX_TAGS = 8
MAX_TAG_LEN = 24
MAX_NOTE = 500


def clean_tags(tags) -> list:
    if isinstance(tags, str):
        tags = tags.replace("，", ",").split(",")
    out = []
    for t in tags or []:
        t = str(t).strip()[:MAX_TAG_LEN]
        if t and t not in out:
            out.append(t)
        if len(out) >= MAX_TAGS:
            break
    return out


class FileMeta:
    def __init__(self, path=None):
        self.path = path or data_path("filemeta.json")
        self._lock = threading.RLock()
        self._data = {}
        self.revision = 0
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                self._data = {str(k): v for k, v in raw.items()
                              if isinstance(v, dict)}
        except (OSError, ValueError):
            self._data = {}

    def _save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    @staticmethod
    def _norm(path) -> str:
        return (path or "").strip().strip("/")

    def get(self, path) -> dict:
        key = self._norm(path)
        with self._lock:
            item = self._data.get(key) or {}
        return {"tags": list(item.get("tags") or []),
                "note": item.get("note") or ""}

    def set(self, path, tags=None, note=None) -> dict:
        key = self._norm(path)
        if not key:
            raise ValueError("路径不能为空")
        with self._lock:
            item = self._data.get(key) or {}
            if tags is not None:
                item["tags"] = clean_tags(tags)
            if note is not None:
                item["note"] = str(note).strip()[:MAX_NOTE]
            item["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
            if item.get("tags") or item.get("note"):
                self._data[key] = item
            else:
                self._data.pop(key, None)
            self.revision += 1
            self._save()
        return {"tags": list(item.get("tags") or []),
                "note": item.get("note") or ""}

    def drop(self, path):
        key = self._norm(path)
        with self._lock:
            dead = [k for k in self._data
                    if k == key or k.startswith(key + "/")]
            if dead:
                for k in dead:
                    self._data.pop(k, None)
                self.revision += 1
                self._save()

    def move(self, old, new):
        old, new = self._norm(old), self._norm(new)
        with self._lock:
            moved = {}
            for k in list(self._data):
                if k == old:
                    moved[new] = self._data.pop(k)
                elif k.startswith(old + "/"):
                    moved[new + k[len(old):]] = self._data.pop(k)
            if moved:
                self._data.update(moved)
                self.revision += 1
                self._save()

    def all(self) -> dict:
        with self._lock:
            return {k: dict(v) for k, v in self._data.items()}
