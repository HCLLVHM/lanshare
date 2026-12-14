"""配置/账号/分享/审计的打包备份与还原。"""
import io
import os
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import datetime

_worker = None
_lock = threading.Lock()
_ALLOWED = {"server_config.json", "shares.json", "users.db", "audit.jsonl"}
_MAX_ENTRY = 64 * 1024 * 1024


class RestoreError(ValueError):
    """备份包不可用（格式/路径/数据库校验失败）。"""


def _read_entry(zf, name):
    info = zf.getinfo(name)
    if info.file_size > _MAX_ENTRY:
        raise RestoreError(f"{name} 超过 64MB，拒绝还原")
    return zf.read(name)


def _valid_json(data, label):
    import json
    try:
        obj = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise RestoreError(f"{label} 不是合法 JSON：{e}") from e
    if not isinstance(obj, dict):
        raise RestoreError(f"{label} 内容不是对象")
    return obj


def _valid_db(data):
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        con = sqlite3.connect(tmp)
        try:
            row = con.execute("PRAGMA quick_check").fetchone()
            if not row or str(row[0]).lower() != "ok":
                raise RestoreError("users.db 完整性检查失败")
            names = {r[0] for r in con.execute(
                "select name from sqlite_master where type='table'")}
            if "users" not in names or "sessions" not in names:
                raise RestoreError("users.db 缺少用户/会话表")
        finally:
            con.close()
    except sqlite3.Error as e:
        raise RestoreError(f"users.db 不是有效数据库：{e}") from e
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def _snapshot(path, stamp):
    if not path or not os.path.isfile(path):
        return ""
    dst = f"{path}.before-restore-{stamp}"
    try:
        shutil.copy2(path, dst)
        return dst
    except OSError:
        return ""


def _replace(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".restore-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def restore_zip(zip_path, config_file="", users_db="", shares_file="",
                audit_file="", restore_audit=False):
    """从 build_zip 生成的包还原；先校验再覆盖，旧文件留存 .before-restore。

    返回 {restored, snapshots, stamp}。调用方应先停止服务并关闭数据库连接，
    之后再让程序重启，避免 Windows 文件占用和旧连接写回。
    """
    try:
        zf = zipfile.ZipFile(zip_path)
    except (OSError, zipfile.BadZipFile) as e:
        raise RestoreError(f"无法打开备份包：{e}") from e
    with zf:
        names = []
        for n in zf.namelist():
            if n.endswith("/"):
                continue
            base = os.path.basename(n)
            if base not in _ALLOWED:
                continue
            if n.startswith(("/", "\\")) or ".." in n.replace("\\", "/").split("/"):
                raise RestoreError(f"备份包包含非法路径：{n}")
            if base in names:
                raise RestoreError(f"备份包重复条目：{base}")
            names.append(base)
        payload = {}
        if "server_config.json" in names:
            cfg = _valid_json(_read_entry(zf, _find(zf, "server_config.json")),
                              "server_config.json")
            payload["config"] = cfg
        if "shares.json" in names:
            payload["shares"] = _valid_json(_read_entry(zf, _find(zf, "shares.json")),
                                            "shares.json")
        if "users.db" in names:
            db_data = _read_entry(zf, _find(zf, "users.db"))
            _valid_db(db_data)
            payload["users"] = db_data
        if restore_audit and "audit.jsonl" in names:
            payload["audit"] = _read_entry(zf, _find(zf, "audit.jsonl"))
    if not payload:
        raise RestoreError("备份包里没有可还原的配置、账号或分享")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshots = []
    if "config" in payload:
        snapshots.append(_snapshot(config_file, stamp))
        import json
        _replace(config_file, json.dumps(payload["config"], ensure_ascii=False,
                                        indent=2).encode("utf-8"))
    if "shares" in payload:
        snapshots.append(_snapshot(shares_file, stamp))
        import json
        _replace(shares_file, json.dumps(payload["shares"], ensure_ascii=False,
                                        indent=2).encode("utf-8"))
    if "audit" in payload:
        snapshots.append(_snapshot(audit_file, stamp))
        _replace(audit_file, payload["audit"])
    if "users" in payload:
        snapshots.append(_snapshot(users_db, stamp))
        for suffix in ("-wal", "-shm"):
            try:
                os.remove(users_db + suffix)
            except OSError:
                pass
        _replace(users_db, payload["users"])
    return {"restored": sorted(payload), "snapshots": [s for s in snapshots if s],
            "stamp": stamp}


def _find(zf, base):
    for n in zf.namelist():
        if not n.endswith("/") and os.path.basename(n) == base:
            return n
    raise RestoreError(f"备份包缺少 {base}")


def build_zip(config_file="", users_db="", shares_file="", audit_file="") -> bytes:
    buf = io.BytesIO()
    tmp_db = ""
    try:
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            if config_file and os.path.isfile(config_file):
                z.write(config_file, "server_config.json")
            if shares_file and os.path.isfile(shares_file):
                z.write(shares_file, "shares.json")
            if audit_file and os.path.isfile(audit_file):
                z.write(audit_file, "audit.jsonl")
            if users_db and os.path.isfile(users_db):
                fd, tmp_db = tempfile.mkstemp(suffix=".db")
                os.close(fd)
                src = sqlite3.connect(f"file:{users_db}?mode=ro", uri=True)
                dst = sqlite3.connect(tmp_db)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
                    src.close()
                z.write(tmp_db, "users.db")
    finally:
        if tmp_db:
            try:
                os.remove(tmp_db)
            except OSError:
                pass
    return buf.getvalue()
def create_backup(out_dir, config_file="", users_db="", shares_file="",
                  audit_file="", keep=7) -> str:
    os.makedirs(out_dir, exist_ok=True)
    name = "LanShare-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".zip"
    path = os.path.join(out_dir, name)
    data = build_zip(config_file, users_db, shares_file, audit_file)
    with open(path, "wb") as f:
        f.write(data)
    backups = sorted(f for f in os.listdir(out_dir)
                     if f.startswith("LanShare-backup-") and f.endswith(".zip"))
    for old in backups[:-max(1, int(keep))]:
        try:
            os.remove(os.path.join(out_dir, old))
        except OSError:
            pass
    return path


class BackupWorker(threading.Thread):
    def __init__(self, interval_hours, out_dir, **paths):
        super().__init__(daemon=True, name="LanShareBackup")
        self.interval = max(1, int(interval_hours)) * 3600
        self.out_dir = out_dir
        self.paths = paths

    def run(self):
        time.sleep(30)
        while True:
            try:
                create_backup(self.out_dir, **self.paths)
            except Exception:
                pass
            time.sleep(self.interval)


def start_worker(interval_hours, out_dir, **paths):
    global _worker
    if interval_hours <= 0:
        return None
    with _lock:
        if _worker is not None and _worker.is_alive():
            return _worker
        _worker = BackupWorker(interval_hours, out_dir, **paths)
        _worker.start()
        return _worker
