"""共享挂载：别名 → 本地目录，虚拟路径解析与访问模式。

对外一律用"虚拟路径"（vpath）：
* 默认挂载（别名为空）：``sub/a.txt``；
* 命名挂载：``资料/2024/a.txt``；
* 挂载根：``""``（默认挂载根）或 ``资料``。

这样 URL、分享记录、审计、缩略图、打包全都可以继续用同一条路径，不需要额外
的 mount 字段，旧的 ``shares.json``（只有相对路径）也天然兼容。
"""
import os
import re
import socket
import urllib.parse

MODE_RW = "rw"        # 读写
MODE_RO = "ro"        # 只读
MODE_DROP = "drop"    # 投递箱：可上传，不可浏览/下载/删除
MODES = (MODE_RW, MODE_RO, MODE_DROP)

_FORBIDDEN = set('/\\?%#:*"<>|\x00')
_RESERVED = {"admin", "login", "api", "__api__", "__share__", "__thumb__",
             "__zip__", "__zip_download__", "__preview__", "__qr__",
             "__icon__", "__metrics__", "manifest.webmanifest", "sw.js"}
MAX_ALIAS = 20


def sanitize_alias(alias: str) -> str:
    alias = (alias or "").strip().strip("/\\")
    alias = "".join(ch for ch in alias if ch not in _FORBIDDEN)
    alias = alias.strip(". ")
    return alias[:MAX_ALIAS]


def alias_error(alias: str) -> str:
    """返回错误说明，合法时返回空串。"""
    if not alias:
        return ""
    if len(alias) > MAX_ALIAS:
        return f"别名最长 {MAX_ALIAS} 个字符"
    if any(ch in _FORBIDDEN for ch in alias):
        return "别名不能包含 / \\ ? % # : * \" < > |"
    if alias.startswith("."):
        return "别名不能以 . 开头"
    if alias.lower() in _RESERVED:
        return f"“{alias}”是保留名称"
    return ""


def _norm_users(value) -> frozenset:
    """可读/可写用户名单；空集合=所有人，'*'=所有人。"""
    if not value:
        return frozenset()
    if isinstance(value, str):
        items = value.replace(";", ",").split(",")
    else:
        items = list(value)
    out = set()
    for item in items:
        name = str(item or "").strip().lower()
        if name == "*":
            return frozenset()
        if name:
            out.add(name[:64])
    return frozenset(out)


def hostname_alias() -> str:
    """默认的 mDNS 名称：主机名.local，冲突概率比 lanshare.local 小得多。"""
    try:
        name = socket.gethostname().split(".")[0]
    except OSError:
        name = ""
    name = re.sub(r"[^A-Za-z0-9-]", "-", name).strip("-").lower()
    return name or "lanshare"


class Mount:
    def __init__(self, alias: str, path: str, mode: str = MODE_RW,
                 read_users=None, write_users=None):
        self.alias = sanitize_alias(alias)
        self.path = os.path.abspath(path) if path else ""
        self.mode = mode if mode in MODES else MODE_RW
        self.read_users = _norm_users(read_users)
        self.write_users = _norm_users(write_users)

    def can_read(self, username: str = "", role: str = "") -> bool:
        if role == "admin":
            return True
        name = (username or "").lower()
        if name and name in self.write_users:
            return True
        if not self.read_users:
            return True
        return name in self.read_users

    def can_write(self, username: str = "", role: str = "") -> bool:
        if role == "admin":
            return True
        if not self.can_read(username, role):
            return False
        if not self.write_users:
            return True
        return (username or "").lower() in self.write_users

    @property
    def writable(self) -> bool:
        return self.mode == MODE_RW

    @property
    def readonly(self) -> bool:
        return self.mode == MODE_RO

    @property
    def drop(self) -> bool:
        return self.mode == MODE_DROP

    @property
    def exists(self) -> bool:
        return bool(self.path) and os.path.isdir(self.path)

    @property
    def label(self) -> str:
        if self.alias:
            return self.alias
        return os.path.basename(self.path.rstrip("/\\")) or "共享"

    def public(self) -> dict:
        info = {"alias": self.alias, "path": self.path, "mode": self.mode,
                "label": self.label, "exists": self.exists}
        try:
            import shutil
            usage = shutil.disk_usage(self.path)
            info["free_gb"] = round(usage.free / 1024 ** 3, 1)
            info["total_gb"] = round(usage.total / 1024 ** 3, 1)
        except (OSError, ValueError):
            pass
        return info

    def to_config(self) -> dict:
        out = {"alias": self.alias, "path": self.path, "mode": self.mode}
        if self.read_users:
            out["read_users"] = sorted(self.read_users)
        if self.write_users:
            out["write_users"] = sorted(self.write_users)
        return out

    def __repr__(self):
        return f"<Mount {self.alias or '(默认)'} {self.path} {self.mode}>"


class MountManager:
    def __init__(self, mounts=None, default_dir: str = ""):
        self.mounts = []
        self._load(mounts, default_dir)

    # ---------- 构建 ----------
    def _load(self, mounts, default_dir):
        raw = list(mounts or [])
        if not raw and default_dir:
            raw = [{"alias": "", "path": default_dir, "mode": MODE_RW}]
        seen = set()
        default = None
        for item in raw:
            if not isinstance(item, dict):
                continue
            alias = sanitize_alias(item.get("alias", ""))
            path = item.get("path") or ""
            if not path:
                continue
            if alias and alias_error(alias):
                continue
            key = alias.lower()
            if key in seen:
                continue
            if not alias and default is not None:
                continue
            mount = Mount(alias, path, item.get("mode", MODE_RW),
                          item.get("read_users"), item.get("write_users"))
            seen.add(key)
            if not alias:
                default = mount
            self.mounts.append(mount)
        self.default_mount = default
        if not self.mounts and default_dir:
            self.mounts = [Mount("", default_dir, MODE_RW)]
            self.default_mount = self.mounts[0]

    @classmethod
    def from_config(cls, cfg) -> "MountManager":
        mounts = getattr(cfg, "mounts", None)
        return cls(mounts, getattr(cfg, "share_dir", "") or os.getcwd())

    # ---------- 查询 ----------
    def all(self) -> list:
        return list(self.mounts)

    def get(self, alias: str):
        alias = sanitize_alias(alias).lower()
        for m in self.mounts:
            if m.alias.lower() == alias:
                return m
        return None

    def by_label(self, name: str):
        """按显示名找挂载（WebDAV 第一级目录用）。"""
        name = (name or "").strip().lower()
        for m in self.mounts:
            if m.label.lower() == name or (m.alias and
                                           m.alias.lower() == name):
                return m
        return None

    def need_chooser(self) -> bool:
        """根路径是否显示"挂载选择页"。"""
        return len(self.mounts) > 1

    def split(self, vpath: str):
        """vpath → (mount, 挂载内相对路径)；无法归属时 (None, 原串)。"""
        vp = (vpath or "").strip("/\\")
        if not vp:
            return self.default_mount, ""
        head, _, rest = vp.partition("/")
        if head:
            for m in self.mounts:
                if m.alias and m.alias.lower() == head.lower():
                    return m, rest
        if self.default_mount is not None:
            return self.default_mount, vp
        return None, vp

    def resolve(self, vpath: str):
        """vpath → 绝对路径；越界/未知挂载返回 None。"""
        mount, rel = self.split(vpath)
        if mount is None or not mount.path:
            return None
        from utils import safe_path
        return safe_path(mount.path, rel)

    def vpath(self, mount, rel: str = "") -> str:
        rel = (rel or "").strip("/\\")
        parts = []
        if mount is not None and mount.alias:
            parts.append(mount.alias)
        if rel:
            parts.append(rel)
        return "/".join(parts)

    def vpath_of_local(self, local: str) -> str:
        real = os.path.realpath(local)
        for m in self.mounts:
            if not m.path:
                continue
            root = os.path.realpath(m.path)
            if os.path.normcase(real) == os.path.normcase(root):
                return self.vpath(m)
            prefix = os.path.normcase(root) + os.sep
            if os.path.normcase(real).startswith(prefix):
                rel = os.path.relpath(real, root)
                return self.vpath(m, rel)
        return ""

    def url_prefix(self, mount) -> str:
        if mount is not None and mount.alias:
            return "/" + urllib.parse.quote(mount.alias) + "/"
        return "/"

    def public_list(self) -> list:
        return [m.public() for m in self.mounts]

    def to_config(self) -> list:
        return [m.to_config() for m in self.mounts]

    def is_readonly(self, vpath: str) -> bool:
        m, _ = self.split(vpath)
        return bool(m and not m.writable)

    def mount_of(self, vpath: str):
        return self.split(vpath)[0]


def set_default_path(mounts, path: str) -> list:
    """把"别名留空"的默认挂载指向 path；没有默认挂载就插一个。"""
    path = os.path.abspath(path)
    out = [dict(m) for m in (mounts or [])]
    target = next((m for m in out if not m.get("alias")), None)
    if target is not None:
        target["path"] = path
    else:
        out.insert(0, {"alias": "", "path": path, "mode": "rw"})
    return out
