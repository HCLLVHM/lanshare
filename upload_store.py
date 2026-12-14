"""分片上传的落盘逻辑（与 HTTP 层解耦，便于单测和维护）。"""
import hashlib
import json
import os
import shutil
import time


STAGE_DIRNAME = ".lanshare_tmp"


def stage_index(upload_tmp: str, uid: str) -> str:
    return os.path.join(upload_tmp, "index", uid)


def upload_dir(upload_tmp: str, uid: str) -> str:
    idx = stage_index(upload_tmp, uid)
    if os.path.isfile(idx):
        try:
            with open(idx, "r", encoding="utf-8") as f:
                d = f.read().strip()
            if d and os.path.isdir(d):
                return d
        except OSError:
            pass
    return os.path.join(upload_tmp, uid)


def bind_index(upload_tmp: str, uid: str, stage_dir: str):
    os.makedirs(os.path.join(upload_tmp, "index"), exist_ok=True)
    try:
        with open(stage_index(upload_tmp, uid), "w", encoding="utf-8") as f:
            f.write(stage_dir)
    except OSError:
        pass


def make_stage(upload_tmp: str, target_dir: str, uid: str) -> str:
    """尽量在目标共享目录里建暂存目录（同盘合并更快），失败退回缓存目录。"""
    if target_dir and os.path.isdir(target_dir):
        try:
            root = os.path.join(target_dir, STAGE_DIRNAME)
            os.makedirs(root, exist_ok=True)
            d = os.path.join(root, uid)
            os.makedirs(d)
            bind_index(upload_tmp, uid, d)
            return d
        except OSError:
            pass
    d = os.path.join(upload_tmp, uid)
    os.makedirs(d)
    return d


def expected_chunk(size: int, chunk_size: int, index: int, total: int) -> int:
    if index < 0 or index >= total:
        return -1
    if index == total - 1:
        return size - chunk_size * index
    return chunk_size


def valid_parts(stage_dir: str, meta: dict) -> list:
    """返回完整的分片序号，顺手清掉大小不对的残片。"""
    try:
        size = int(meta.get("size") or 0)
        total = int(meta.get("total_chunks") or 0)
        chunk_size = int(meta.get("chunk_size") or 0) or 5 * 1024 * 1024
    except (TypeError, ValueError):
        return []
    good = []
    try:
        names = os.listdir(stage_dir)
    except OSError:
        return []
    for name in names:
        if not (name.endswith(".part") and name[:8].isdigit()):
            continue
        index = int(name[:8])
        path = os.path.join(stage_dir, name)
        want = expected_chunk(size, chunk_size, index, total)
        try:
            have = os.path.getsize(path)
        except OSError:
            continue
        if want > 0 and have == want:
            good.append(index)
        else:
            try:
                os.remove(path)
            except OSError:
                pass
    return sorted(good)


def merge(stage_dir: str, meta: dict, target_dir: str, base: str,
          chunk=4 * 1024 * 1024) -> tuple:
    """把分片按序合并到目标目录，返回 (最终路径, 大小)。"""
    total = int(meta.get("total_chunks") or 0)
    valid = valid_parts(stage_dir, meta)
    if len(valid) != total:
        missing = [i for i in range(total) if i not in set(valid)]
        raise ValueError(("missing", missing))
    os.makedirs(target_dir, exist_ok=True)
    dst = os.path.join(target_dir, base)
    stem, ext = os.path.splitext(base)
    n = 1
    while os.path.exists(dst):
        dst = os.path.join(target_dir, f"{stem}_{n}{ext}")
        n += 1
    try:
        with open(dst, "wb") as out:
            for i in valid:
                with open(os.path.join(stage_dir, f"{i:08d}.part"), "rb") as src:
                    shutil.copyfileobj(src, out, chunk)
        return dst, os.path.getsize(dst)
    except OSError:
        try:
            os.remove(dst)
        except OSError:
            pass
        raise


def purge(upload_tmp: str, stage_dir: str, uid: str):
    shutil.rmtree(stage_dir, ignore_errors=True)
    parent = os.path.dirname(stage_dir)
    if os.path.basename(parent) == STAGE_DIRNAME:
        try:
            os.rmdir(parent)
        except OSError:
            pass
    try:
        os.remove(stage_index(upload_tmp, uid))
    except OSError:
        pass


def read_meta(stage_dir: str) -> dict:
    with open(os.path.join(stage_dir, "meta.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def write_meta(stage_dir: str, meta: dict):
    with open(os.path.join(stage_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f)


# ---------- 秒传：内容哈希索引 ----------
def hashes_dir(upload_tmp: str) -> str:
    d = os.path.join(upload_tmp, "hashes")
    os.makedirs(d, exist_ok=True)
    return d


def hash_file(path: str, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            data = f.read(chunk)
            if not data:
                break
            h.update(data)
    return h.hexdigest()


def find_hash(upload_tmp: str, sha: str, size: int):
    """命中返回已存在的绝对路径，否则 None。"""
    if not sha or len(sha) != 64:
        return None
    p = os.path.join(hashes_dir(upload_tmp), sha + ".json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
    path = info.get("path") or ""
    if info.get("size") != size or not os.path.isfile(path):
        return None
    return path


def remember_hash(upload_tmp: str, sha: str, path: str, size: int):
    if not sha or len(sha) != 64:
        return
    try:
        d = hashes_dir(upload_tmp)
        with open(os.path.join(d, sha + ".json"),
                  "w", encoding="utf-8") as f:
            json.dump({"path": os.path.abspath(path), "size": size,
                       "at": time.time()}, f)
    except OSError:
        pass


def cleanup_index(upload_tmp: str, older_than: float = 3600) -> int:
    """启动时清理过期的分片暂存目录 / 索引（断电残留）。"""
    removed = 0
    idx_dir = os.path.join(upload_tmp, "index")
    if os.path.isdir(idx_dir):
        now = time.time()
        for name in os.listdir(idx_dir):
            full = os.path.join(idx_dir, name)
            try:
                if older_than and now - os.path.getmtime(full) < older_than:
                    continue
            except OSError:
                continue
            try:
                with open(full, "r", encoding="utf-8") as f:
                    stage = f.read().strip()
            except OSError:
                stage = ""
            if stage and os.path.isdir(stage):
                shutil.rmtree(stage, ignore_errors=True)
                parent = os.path.dirname(stage)
                if os.path.basename(parent) == STAGE_DIRNAME:
                    try:
                        os.rmdir(parent)
                    except OSError:
                        pass
                removed += 1
            try:
                os.remove(full)
            except OSError:
                pass
    return removed


def cleanup_hashes(upload_tmp: str, max_age: float = 30 * 86400) -> int:
    """清掉指向已删除文件或过旧的秒传索引。"""
    d = os.path.join(upload_tmp, "hashes")
    if not os.path.isdir(d):
        return 0
    now = time.time()
    removed = 0
    for name in os.listdir(d):
        if not name.endswith(".json"):
            continue
        full = os.path.join(d, name)
        try:
            with open(full, "r", encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, json.JSONDecodeError):
            info = {}
        path = info.get("path") or ""
        old = now - float(info.get("at") or 0) > max_age
        if not path or not os.path.isfile(path) or old:
            try:
                os.remove(full)
                removed += 1
            except OSError:
                pass
    return removed
