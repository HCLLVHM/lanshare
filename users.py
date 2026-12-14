"""SQLite + bcrypt 用户与会话。

性能：整进程复用一条 SQLite 连接（WAL + synchronous=NORMAL），由锁串行化
访问，避免每个 HTTP 请求都新建连接、重设 PRAGMA。写操作很少，读操作极快。

安全：没有 bcrypt 时不再退化成明文存储，改用 PBKDF2；校验时对不存在的用户
也做一次等价的哈希运算，避免"用户名是否存在"被响应时间泄露。
"""
import hashlib
import hmac
import secrets
import sqlite3
import threading

from paths import data_path
import time

try:
    import bcrypt
    HAS_BCRYPT = True
except ImportError:
    HAS_BCRYPT = False

_PBKDF2_ROUNDS = 120_000
_PBKDF2_PREFIX = b"pbkdf2$"
# 用于不存在的用户：固定跑一次 bcrypt，抹平时序差异
_DUMMY_HASH = (bcrypt.hashpw(b"lanshare-dummy", bcrypt.gensalt(rounds=10))
               if HAS_BCRYPT else None)


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash BLOB NOT NULL,
    role TEXT NOT NULL DEFAULT 'viewer',
    quota_mb INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    totp_secret TEXT NOT NULL DEFAULT '',
    totp_enabled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at REAL NOT NULL,
    created_at TEXT NOT NULL,
    ip TEXT DEFAULT '',
    device TEXT DEFAULT '',
    last_seen REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sessions_exp ON sessions(expires_at);
CREATE TABLE IF NOT EXISTS file_usage (
    user_id INTEGER NOT NULL,
    path TEXT PRIMARY KEY,
    size INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_file_usage_user ON file_usage(user_id);
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    device_key TEXT NOT NULL,
    name TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL,
    last_seen REAL NOT NULL,
    UNIQUE(user_id, device_key)
);
CREATE INDEX IF NOT EXISTS idx_devices_status ON devices(status);
"""


def _hash_password(password: str):
    raw = password.encode("utf-8")
    if HAS_BCRYPT:
        return bcrypt.hashpw(raw, bcrypt.gensalt())
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", raw, salt.encode("ascii"), _PBKDF2_ROUNDS)
    return _PBKDF2_PREFIX + salt.encode("ascii") + b"$" + dk.hex().encode("ascii")


def _check_password(password: str, stored) -> bool:
    if not stored:
        return False
    if isinstance(stored, str):
        stored = stored.encode("utf-8")
    raw = password.encode("utf-8")
    try:
        if stored.startswith(b"$2") and HAS_BCRYPT:
            return bcrypt.checkpw(raw, stored)
        if stored.startswith(_PBKDF2_PREFIX):
            _, salt, digest = stored.split(b"$", 2)
            dk = hashlib.pbkdf2_hmac("sha256", raw, salt, _PBKDF2_ROUNDS)
            return hmac.compare_digest(dk.hex().encode("ascii"), digest)
        # 极老的数据（无 bcrypt 时代）写入的明文
        return hmac.compare_digest(stored, raw)
    except (ValueError, TypeError):
        return False


class UserDB:
    def __init__(self, path=None):
        path = path or data_path("users.db")
        self.path = path
        self._lock = threading.RLock()
        self._conn = None
        self._init_db()

    def _connect(self):
        with self._lock:
            if self._conn is None:
                conn = sqlite3.connect(self.path, timeout=10,
                                       check_same_thread=False)
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA busy_timeout=10000")
                self._conn = conn
            return self._conn

    def _init_db(self):
        with self._lock:
            conn = self._connect()
            conn.executescript(SCHEMA)
            # 老库补列：登录 IP
            cols = {r[1] for r in conn.execute("PRAGMA table_info(sessions)")}
            if "ip" not in cols:
                conn.execute("ALTER TABLE sessions ADD COLUMN ip TEXT DEFAULT ''")
            if "device" not in cols:
                conn.execute("ALTER TABLE sessions ADD COLUMN device TEXT DEFAULT ''")
            if "last_seen" not in cols:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN last_seen REAL DEFAULT 0")
            ucols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
            if "quota_mb" not in ucols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN quota_mb INTEGER NOT NULL DEFAULT 0")
            if "totp_secret" not in ucols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN totp_secret TEXT NOT NULL DEFAULT ''")
            if "totp_enabled" not in ucols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0")
            conn.commit()

    # ---------- 设备准入 ----------
    def device_status(self, user_id, key):
        with self._lock:
            row = self._connect().execute(
                "SELECT id, status, name FROM devices "
                "WHERE user_id = ? AND device_key = ?",
                (user_id, (key or "")[:128])).fetchone()
        if not row:
            return None
        return {"id": row[0], "status": row[1], "name": row[2]}

    def register_device(self, user_id, key, name=""):
        now = time.time()
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO devices(user_id,device_key,name,status,"
                "created_at,last_seen) VALUES(?,?,?,'pending',?,?) "
                "ON CONFLICT(user_id,device_key) DO UPDATE SET "
                "name=excluded.name,last_seen=excluded.last_seen",
                (user_id, (key or "")[:128], (name or "")[:64], now, now))
            conn.commit()

    def list_devices(self, status=""):
        sql = ("SELECT d.id,d.user_id,u.username,d.name,d.status,"
               "d.created_at,d.last_seen FROM devices d "
               "JOIN users u ON u.id=d.user_id")
        args = []
        if status:
            sql += " WHERE d.status = ?"
            args.append(status)
        sql += " ORDER BY d.created_at DESC"
        with self._lock:
            rows = self._connect().execute(sql, args).fetchall()
        return [{"id": r[0], "user_id": r[1], "username": r[2],
                 "name": r[3], "status": r[4],
                 "created_at": r[5], "last_seen": r[6]} for r in rows]

    def set_device_status(self, device_id, status):
        if status not in ("approved", "rejected"):
            raise ValueError("bad status")
        with self._lock:
            conn = self._connect()
            cur = conn.execute("UPDATE devices SET status = ? WHERE id = ?",
                               (status, int(device_id)))
            conn.commit()
            return cur.rowcount > 0

    def close(self):
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None

    # ---------- 用户 ----------
    def has_users(self) -> bool:
        with self._lock:
            row = self._connect().execute(
                "SELECT 1 FROM users LIMIT 1").fetchone()
            return row is not None

    def create_user(self, username: str, password: str, role: str = "viewer",
                    quota_mb: int = 0):
        username = (username or "").strip()
        if not username or not password:
            raise ValueError("用户名和密码不能为空")
        if role not in ("admin", "editor", "viewer"):
            raise ValueError("角色必须是 admin / editor / viewer")
        pw_hash = _hash_password(password)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, quota_mb, "
                    "created_at) VALUES (?, ?, ?, ?, ?)",
                    (username, pw_hash, role, max(0, int(quota_mb or 0)),
                     time.strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                raise ValueError(f"用户 {username} 已存在")

    def verify(self, username: str, password: str):
        with self._lock:
            row = self._connect().execute(
                "SELECT id, password_hash, role, totp_secret, totp_enabled "
                "FROM users WHERE username = ?",
                (username or "",)).fetchone()
        if not row:
            if _DUMMY_HASH:
                try:
                    bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH)
                except (ValueError, TypeError):
                    pass
            return None
        uid, pw_hash, role, totp_secret, totp_enabled = row
        if not _check_password(password, pw_hash):
            return None
        return {"id": uid, "username": username, "role": role,
                "totp_secret": totp_secret or "",
                "totp_enabled": bool(totp_enabled)}

    def get_by_username(self, username: str):
        with self._lock:
            row = self._connect().execute(
                "SELECT id, username, role, totp_secret, totp_enabled "
                "FROM users WHERE username = ?",
                ((username or "").strip(),)).fetchone()
        if not row:
            return None
        return {"id": row[0], "username": row[1], "role": row[2],
                "totp_secret": row[3] or "", "totp_enabled": bool(row[4])}

    def get_user(self, user_id):
        with self._lock:
            row = self._connect().execute(
                "SELECT id, username, role, quota_mb FROM users WHERE id = ?",
                (user_id,)).fetchone()
        if not row:
            return None
        used = self.usage(row[0])
        return {"id": row[0], "username": row[1], "role": row[2],
                "quota_mb": row[3], "used": used}

    def list_users(self):
        with self._lock:
            rows = self._connect().execute(
                "SELECT id, username, role, created_at, quota_mb "
                "FROM users ORDER BY id").fetchall()
            used = {uid: n for uid, n in self._connect().execute(
                "SELECT user_id, COALESCE(SUM(size),0) FROM file_usage "
                "GROUP BY user_id").fetchall()}
        return [{"id": r[0], "username": r[1], "role": r[2],
                 "created_at": r[3], "quota_mb": r[4],
                 "used": used.get(r[0], 0)} for r in rows]

    def rename_user(self, user_id, new_name: str):
        new_name = (new_name or "").strip()
        if not new_name:
            raise ValueError("用户名不能为空")
        if len(new_name) > 32:
            raise ValueError("用户名最长 32 个字符")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE users SET username = ? WHERE id = ?",
                             (new_name, user_id))
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                raise ValueError(f"用户 {new_name} 已存在")

    def delete_user(self, user_id):
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()

    # ---------- 配额 ----------
    def set_quota(self, user_id, quota_mb):
        with self._lock:
            conn = self._connect()
            conn.execute("UPDATE users SET quota_mb = ? WHERE id = ?",
                         (max(0, int(quota_mb or 0)), user_id))
            conn.commit()

    def usage(self, user_id) -> int:
        with self._lock:
            row = self._connect().execute(
                "SELECT COALESCE(SUM(size),0) FROM file_usage WHERE user_id = ?",
                (user_id,)).fetchone()
        return int(row[0] or 0)

    def quota_info(self, user_id):
        with self._lock:
            row = self._connect().execute(
                "SELECT quota_mb FROM users WHERE id = ?", (user_id,)).fetchone()
            used = self._connect().execute(
                "SELECT COALESCE(SUM(size),0) FROM file_usage WHERE user_id = ?",
                (user_id,)).fetchone()[0]
        return {"quota_mb": (row[0] if row else 0), "used": int(used or 0),
                "quota_bytes": max(0, int(row[0] or 0)) * 1024 * 1024}

    def record_file(self, user_id, path, size):
        """记录某用户上传的文件占用（path 为虚拟路径）。"""
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO file_usage (user_id, path, size, updated_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(path) DO UPDATE SET "
                "user_id=excluded.user_id, size=excluded.size, "
                "updated_at=excluded.updated_at",
                (user_id, path, max(0, int(size)),
                 time.strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()

    def drop_path(self, path):
        """删除文件/目录后回收配额（目录按前缀）。"""
        path = (path or "").strip("/")
        if not path:
            return
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM file_usage WHERE path = ? OR path LIKE ?",
                         (path, path + "/%"))
            conn.commit()

    def update_role(self, user_id, role):
        if role not in ("admin", "editor", "viewer"):
            raise ValueError("角色必须是 admin / editor / viewer")
        with self._lock:
            conn = self._connect()
            conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            conn.commit()

    def count_admins(self) -> int:
        with self._lock:
            row = self._connect().execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()
        return int(row[0] or 0)

    def is_last_admin(self, user_id) -> bool:
        """该用户是否唯一的 admin；禁止删除/降级，避免把自己锁在外面。"""
        with self._lock:
            row = self._connect().execute(
                "SELECT role FROM users WHERE id = ?", (int(user_id),)).fetchone()
            if not row or row[0] != "admin":
                return False
            n = self._connect().execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
        return int(n or 0) <= 1

    def change_password(self, user_id, password: str):
        if not password or len(password) < 6:
            raise ValueError("密码至少 6 位")
        with self._lock:
            conn = self._connect()
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                         (_hash_password(password), user_id))
            conn.commit()

    # ---------- 会话 ----------
    def create_session(self, user_id: int, ttl_seconds: int = 7 * 86400,
                       ip: str = "", device: str = "") -> str:
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires = time.time() + ttl_seconds
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at, "
                "created_at, ip, device, last_seen) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (token_hash, user_id, expires,
                 time.strftime("%Y-%m-%d %H:%M:%S"), ip or "",
                 (device or "")[:64], time.time()))
            conn.commit()
        return token

    def verify_session(self, token: str):
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with self._lock:
            row = self._connect().execute("""
                SELECT s.user_id, s.expires_at, u.username, u.role,
                       s.device, s.last_seen
                FROM sessions s JOIN users u ON s.user_id = u.id
                WHERE s.token_hash = ?
            """, (token_hash,)).fetchone()
            if not row:
                return None
            uid, expires, username, role, device, last_seen = row
            if expires < time.time():
                conn = self._connect()
                conn.execute("DELETE FROM sessions WHERE token_hash = ?",
                             (token_hash,))
                conn.commit()
                return None
            now = time.time()
            if now - float(last_seen or 0) > 30:
                conn = self._connect()
                conn.execute("UPDATE sessions SET last_seen = ? WHERE token_hash = ?",
                             (now, token_hash))
                conn.commit()
                last_seen = now
        return {"id": uid, "username": username, "role": role,
                "device": device or "", "last_seen": float(last_seen or 0)}

    def revoke_session(self, token: str):
        if not token:
            return
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            conn.commit()

    def list_sessions(self):
        now = time.time()
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
            conn.commit()
            rows = conn.execute("""
                SELECT s.token_hash, u.username, u.role, s.expires_at,
                       s.created_at, s.ip, s.device, s.last_seen
                FROM sessions s JOIN users u ON s.user_id = u.id
                ORDER BY s.expires_at DESC
            """).fetchall()
        return [{"token_hash": r[0], "username": r[1], "role": r[2],
                 "expires_at": r[3], "created_at": r[4], "ip": r[5] or "",
                 "device": r[6] or "", "last_seen": r[7] or 0}
                for r in rows]

    def set_session_device(self, token_hash: str, device: str) -> bool:
        with self._lock:
            conn = self._connect()
            cur = conn.execute(
                "UPDATE sessions SET device = ? WHERE token_hash = ?",
                ((device or "")[:64], token_hash))
            conn.commit()
            return cur.rowcount > 0

    def revoke_session_hash(self, token_hash: str) -> bool:
        with self._lock:
            conn = self._connect()
            cur = conn.execute("DELETE FROM sessions WHERE token_hash = ?",
                               (token_hash,))
            conn.commit()
            return cur.rowcount > 0

    def revoke_user_sessions(self, user_id: int):
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.commit()

    def revoke_other_sessions(self, user_id: int, keep_hash: str = "") -> int:
        with self._lock:
            conn = self._connect()
            if keep_hash:
                cur = conn.execute(
                    "DELETE FROM sessions WHERE user_id = ? AND token_hash <> ?",
                    (int(user_id), keep_hash))
            else:
                cur = conn.execute(
                    "DELETE FROM sessions WHERE user_id = ?", (int(user_id),))
            conn.commit()
            return int(cur.rowcount or 0)

    def purge_expired(self) -> int:
        with self._lock:
            conn = self._connect()
            cur = conn.execute("DELETE FROM sessions WHERE expires_at < ?",
                               (time.time(),))
            conn.commit()
            return cur.rowcount

    # ---------- 引导 ----------
    def set_totp(self, user_id: int, secret: str, enabled: bool) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "UPDATE users SET totp_secret=?, totp_enabled=? WHERE id=?",
                ((secret or "").strip(), 1 if enabled else 0, int(user_id)))
            conn.commit()

    def totp_state(self, user_id: int):
        with self._lock:
            row = self._connect().execute(
                "SELECT totp_secret, totp_enabled FROM users WHERE id=?",
                (int(user_id),)).fetchone()
        if not row:
            return None
        return {"secret": row[0] or "", "enabled": bool(row[1])}

    def ensure_admin(self, username: str = "admin", password: str = None) -> str:
        """若不存在任何用户，创建 admin，返回实际密码。"""
        if self.has_users():
            return ""
        pwd = password or secrets.token_urlsafe(12)
        self.create_user(username, pwd, "admin")
        return pwd
