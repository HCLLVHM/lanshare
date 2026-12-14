"""文件相关的纯逻辑：按名字搜索。"""
import os
import time
import urllib.parse

from utils import is_hidden

SKIP_DIRS = {"__pycache__", "node_modules", ".git", ".venv", "venv"}


def search_names(mounts, show_hidden, vpath, query, limit=80,
                 timeout=3.0):
    """在多个共享位置里按文件名搜索，返回列表。"""
    q = (query or "").strip().lower()[:64]
    results = []
    if not q:
        return results
    deadline = time.time() + timeout
    for mount in mounts.all():
        if mount.drop or not mount.exists:
            continue
        for root, dirs, files in os.walk(mount.path):
            if time.time() > deadline:
                return results
            dirs[:] = [d for d in dirs
                       if (show_hidden or not is_hidden(d))
                       and d.lower() not in SKIP_DIRS]
            for name in list(dirs) + list(files):
                if q not in name.lower():
                    continue
                full = os.path.join(root, name)
                vp = vpath(full)
                results.append({
                    "name": name,
                    "path": vp,
                    "url": "/" + urllib.parse.quote(vp),
                    "is_dir": os.path.isdir(full),
                })
                if len(results) >= limit:
                    return results
    return results
