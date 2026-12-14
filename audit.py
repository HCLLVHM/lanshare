"""Structured audit log (5 MB rotation to .1)."""
import hashlib
import hmac
import json
import os
import threading
from datetime import datetime

from paths import data_path

AUDIT_FILE = data_path("audit.jsonl")
MAX_BYTES = 5 * 1024 * 1024


class AuditLog:
    def __init__(self, path: str = AUDIT_FILE, enabled: bool = True,
                 max_bytes: int = MAX_BYTES, sign_key: str = ""):
        self.path = path
        self.enabled = enabled
        self.max_bytes = max_bytes
        self.sign_key = sign_key or os.environ.get("LANSHARE_AUDIT_KEY", "")
        self._lock = threading.Lock()
        self._size = 0
        self._check_size()
        self._tail_hash = self._load_tail_hash()

    def _check_size(self):
        try:
            self._size = os.path.getsize(self.path)
        except OSError:
            self._size = 0

    def _load_tail_hash(self) -> str:
        """Return the hash of the newest entry, if it has one."""
        for path in (self.path, self.path + ".1"):
            try:
                with open(path, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    f.seek(max(0, f.tell() - 65536))
                    lines = f.read().decode("utf-8", "replace").splitlines()
                for line in reversed(lines):
                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(entry, dict) and entry.get("hash"):
                        return str(entry["hash"])
            except OSError:
                continue
        return ""

    def _rotate(self):
        try:
            if os.path.exists(self.path + ".1"):
                os.remove(self.path + ".1")
            os.replace(self.path, self.path + ".1")
        except OSError:
            pass
        self._size = 0

    @staticmethod
    def _entry_hash(entry: dict) -> str:
        body = {k: v for k, v in entry.items() if k != "hash"}
        raw = json.dumps(body, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"))
        return hashlib.sha256(
            (str(body.get("prev") or "") + raw).encode("utf-8")).hexdigest()

    def write(self, ip: str, action: str, target: str = "",
              result: str = "ok", user: str = "", **extra):
        if not self.enabled:
            return
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "ip": ip, "user": user or "-",
            "action": action, "target": target, "result": result,
        }
        entry.update(extra)
        entry["prev"] = self._tail_hash
        entry["hash"] = self._entry_hash(entry)
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        data = line.encode("utf-8")
        with self._lock:
            if self.max_bytes and self._size + len(data) > self.max_bytes:
                self._rotate()
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(line)
                self._size += len(data)
                self._tail_hash = entry["hash"]
            except OSError:
                pass

    def read_lines(self, limit: int = 300):
        lines = []
        for path in (self.path + ".1", self.path):
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    lines.extend(f.readlines())
            except OSError:
                pass
        return lines[-limit:]

    def count(self) -> int:
        total = 0
        for path in (self.path + ".1", self.path):
            try:
                with open(path, "rb") as f:
                    total += sum(1 for _ in f)
            except OSError:
                pass
        return total

    def verify(self) -> dict:
        """Check the hash chain from oldest retained line to newest.

        Legacy lines written before hash chaining are counted and skipped.
        """
        checked = legacy = broken = 0
        first_bad = 0
        prev = ""
        line_no = 0
        for path in (self.path + ".1", self.path):
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line_no += 1
                        try:
                            entry = json.loads(line)
                        except json.JSONDecodeError:
                            broken += 1
                            first_bad = first_bad or line_no
                            continue
                        if not isinstance(entry, dict):
                            broken += 1
                            first_bad = first_bad or line_no
                            continue
                        if not entry.get("hash"):
                            legacy += 1
                            continue
                        checked += 1
                        if str(entry.get("prev") or "") != prev or \
                                self._entry_hash(entry) != entry.get("hash"):
                            broken += 1
                            first_bad = first_bad or line_no
                        prev = str(entry.get("hash") or "")
            except OSError:
                continue
        return {"ok": broken == 0, "checked": checked, "legacy": legacy,
                "broken": broken, "first_bad": first_bad,
                "tail": prev}

    def stats(self, days: int = 7) -> dict:
        entries = []
        for line in self.read_lines(100000):
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return _daily_stats(entries, max(1, min(int(days), 90)))

    def export_csv(self) -> str:
        fields = ["time", "user", "ip", "action", "target", "result"]
        out = [",".join(fields)]
        for line in self.read_lines(100000):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            row = []
            for f in fields:
                v = str(e.get(f, "")).replace('"', '""')
                row.append('"' + v + '"')
            out.append(",".join(row))
        return "\r\n".join(out) + "\r\n"

    def sign_export(self, data: bytes) -> str:
        """HMAC-SHA256 of an export payload, or empty when no key is set."""
        key = (self.sign_key or "").encode("utf-8")
        if not key:
            return ""
        return "sha256=" + hmac.new(key, data, hashlib.sha256).hexdigest()


def _daily_stats(entries, days=7):
    from collections import Counter, defaultdict
    from datetime import date, timedelta

    today = date.today()
    days_list = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    table = {d.isoformat(): {"date": d.isoformat(), "uploads": 0,
                             "downloads": 0, "shares": 0, "deletes": 0,
                             "total": 0} for d in days_list}
    users = Counter()
    for e in entries:
        try:
            d = str(e.get("time", ""))[:10]
        except Exception:
            continue
        row = table.get(d)
        if row is None:
            continue
        action = str(e.get("action") or "")
        row["total"] += 1
        if action in ("upload", "upload_instant"):
            row["uploads"] += 1
            try:
                users[e.get("user") or "-"] += int(e.get("size") or 0)
            except (TypeError, ValueError):
                pass
        elif action in ("download", "download_zip"):
            row["downloads"] += 1
        elif action.startswith("share"):
            row["shares"] += 1
        elif action in ("delete", "trash", "batch_delete"):
            row["deletes"] += 1
    return {
        "days": [table[d.isoformat()] for d in days_list],
        "users": [{"user": u, "bytes": b}
                  for u, b in users.most_common(10)],
    }
