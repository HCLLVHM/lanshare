"""回收站：删除先进这里，管理员可以恢复或清空。

存储（默认在程序目录，跨盘删除会退化成"复制 + 删除"，大文件会慢）::

    trash/
      index.json                       # 元数据
      files/<id>/<原文件名>            # 实际内容

条目字段：id / vpath（虚拟路径）/ alias（挂载）/ name / is_dir / size /
deleted_by / deleted_at / ip。
"""
import json
import os
import secrets
import shutil
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
from paths import data_path

TRASH_DIR = data_path("trash")


def _dir_size(path: str) -> int:
    total = 0
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


class Trash:
    def __init__(self, root: str = "", days: int = 30, max_mb: int = 5120):
        self.root = root or TRASH_DIR
        self.files_dir = os.path.join(self.root, "files")
        self.index_path = os.path.join(self.root, "index.json")
        self.days = max(1, int(days))
        self.max_bytes = max(1, int(float(max_mb) * 1024 * 1024))
        self._lock = threading.RLock()
        self.items = {}
        os.makedirs(self.files_dir, exist_ok=True)
        self._load()
        self.auto_purge()

    # ---------- 持久化 ----------
    def _load(self):
        if not os.path.exists(self.index_path):
            return
        try:
            with open(self.index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(data, dict):
            self.items = {k: v for k, v in data.items() if isinstance(v, dict)}

    def _save(self):
        tmp = self.index_path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.items, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.index_path)
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass

    # ---------- 查询 ----------
    def list(self):
        with self._lock:
            out = [dict(v, id=k) for k, v in self.items.items()]
        out.sort(key=lambda x: x.get("deleted_at", 0), reverse=True)
        return out

    def get(self, item_id: str):
        with self._lock:
            item = self.items.get(item_id)
            return dict(item, id=item_id) if item else None

    def stats(self):
        with self._lock:
            count = len(self.items)
            total = sum(int(v.get("size") or 0) for v in self.items.values())
        return {"count": count, "bytes": total, "max_bytes": self.max_bytes,
                "days": self.days}

    def _path(self, item_id: str, name: str) -> str:
        return os.path.join(self.files_dir, item_id, name)

    # ---------- 写入 ----------
    def move_in(self, local: str, vpath: str, user: str = "", ip: str = "",
                device: str = ""):
        """把文件/目录移进回收站；返回条目，失败抛 OSError。"""
        if not os.path.exists(local):
            raise FileNotFoundError(local)
        name = os.path.basename(local.rstrip("/\\")) or "item"
        item_id = secrets.token_hex(8)
        dest_dir = os.path.join(self.files_dir, item_id)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, name)
        size = _dir_size(local)
        is_dir = os.path.isdir(local)
        with self._lock:
            try:
                shutil.move(local, dest)
            except Exception:
                shutil.rmtree(dest_dir, ignore_errors=True)
                raise
            item = {
                "vpath": vpath,
                "alias": vpath.split("/", 1)[0] if "/" in vpath else "",
                "name": name,
                "is_dir": is_dir,
                "size": size,
                "deleted_by": user,
                "device": device,
                "deleted_at": time.time(),
                "ip": ip,
            }
            self.items[item_id] = item
            self._save()
        return dict(item, id=item_id)

    def restore(self, item_id: str, mounts):
        """恢复到原位置；目标重名时自动加 _1，父目录不存在则重建。"""
        with self._lock:
            item = self.items.get(item_id)
            if not item:
                raise ValueError("回收站里没有这一项")
            src = self._path(item_id, item["name"])
            if not os.path.exists(src):
                self.items.pop(item_id, None)
                self._save()
                raise ValueError("回收站文件已丢失")
            target = mounts.resolve(item["vpath"])
            if not target:
                raise ValueError("原共享位置已不存在")
            if os.path.exists(target):
                stem, ext = os.path.splitext(target)
                n = 1
                while os.path.exists(f"{stem}_{n}{ext}"):
                    n += 1
                target = f"{stem}_{n}{ext}"
            os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
            shutil.move(src, target)
            self.items.pop(item_id, None)
            self._save()
            shutil.rmtree(os.path.dirname(src), ignore_errors=True)
        return target

    def delete(self, item_id: str) -> bool:
        with self._lock:
            item = self.items.pop(item_id, None)
            if not item:
                return False
            shutil.rmtree(os.path.join(self.files_dir, item_id), ignore_errors=True)
            self._save()
        return True

    def empty(self) -> int:
        with self._lock:
            n = len(self.items)
            for item_id in list(self.items):
                shutil.rmtree(os.path.join(self.files_dir, item_id),
                              ignore_errors=True)
            self.items.clear()
            self._save()
        return n

    # ---------- 自动清理 ----------
    def auto_purge(self) -> int:
        removed = 0
        now = time.time()
        cutoff = now - self.days * 86400
        with self._lock:
            dead = [k for k, v in self.items.items()
                    if float(v.get("deleted_at") or 0) < cutoff]
            for item_id in dead:
                shutil.rmtree(os.path.join(self.files_dir, item_id),
                              ignore_errors=True)
                self.items.pop(item_id, None)
                removed += 1
            total = sum(int(v.get("size") or 0) for v in self.items.values())
            if total > self.max_bytes:
                oldest = sorted(self.items.items(),
                                key=lambda kv: kv[1].get("deleted_at", 0))
                for item_id, item in oldest:
                    if total <= self.max_bytes:
                        break
                    shutil.rmtree(os.path.join(self.files_dir, item_id),
                                  ignore_errors=True)
                    self.items.pop(item_id, None)
                    total -= int(item.get("size") or 0)
                    removed += 1
            if removed:
                self._save()
        return removed
