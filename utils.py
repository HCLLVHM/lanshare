"""路径安全、图标、格式化、Range 解析、文件分类。"""
import os

CATEGORY_EXTS = {
    "image": {"jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "ico"},
    "video": {"mp4", "mkv", "avi", "mov", "webm", "flv", "wmv", "m4v"},
    "audio": {"mp3", "wav", "flac", "ogg", "m4a", "aac"},
    "archive": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz"},
    "code": {"py", "js", "ts", "html", "css", "json", "xml", "yaml", "yml",
             "c", "cpp", "h", "java", "go", "rs", "sh", "bat", "sql", "vue"},
    "doc": {"doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods"},
    "pdf": {"pdf"},
    "text": {"txt", "md", "log", "csv", "ini", "conf"},
}

TEXT_EXTS = {"txt", "md", "py", "js", "ts", "html", "css", "json", "xml",
             "yaml", "yml", "log", "csv", "ini", "conf", "sh", "bat", "c",
             "cpp", "h", "java", "go", "rs", "sql"}

_EXT_TO_CATEGORY = {}
for _cat, _exts in CATEGORY_EXTS.items():
    for _e in _exts:
        _EXT_TO_CATEGORY[_e] = _cat


def classify_file(filename: str, is_dir: bool = False) -> str:
    if is_dir:
        return "folder"
    if "." not in filename:
        return "file"
    ext = filename.rsplit(".", 1)[-1].lower()
    return _EXT_TO_CATEGORY.get(ext, "file")


def get_file_icon(filename: str, is_dir: bool = False) -> str:
    return classify_file(filename, is_dir)


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 ** 2:
        return f"{size / 1024:.1f} KB"
    if size < 1024 ** 3:
        return f"{size / 1024 ** 2:.2f} MB"
    return f"{size / 1024 ** 3:.2f} GB"


def safe_path(base: str, user_path: str):
    """把用户给的相对路径解析到 base 之内，越界或非法返回 None。"""
    if user_path and "\x00" in user_path:
        return None
    base_real = os.path.realpath(base)
    base_key = os.path.normcase(base_real)
    user_path = (user_path or "").strip("/\\")
    # 无论运行在哪个平台，都拒绝 Windows 盘符路径（如 C:\\Windows\\win.ini）
    if len(user_path) >= 2 and user_path[1] == ":" and user_path[0].isalpha():
        return None
    if os.path.isabs(user_path) or (os.name == "nt" and ":" in user_path):
        return None
    target = os.path.realpath(os.path.join(base_real, user_path))
    try:
        if os.path.commonpath([base_key, os.path.normcase(target)]) != base_key:
            return None
    except ValueError:
        return None
    return target


WIN_BAD_CHARS = '<>:"/\\|?*'
WIN_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def invalid_filename_reason(name: str) -> str:
    """返回文件名不可用的原因；空字符串表示可用（不自动改名）。"""
    if not name or not name.strip():
        return "文件名为空"
    if any(ord(ch) < 32 for ch in name):
        return "文件名包含控制字符"
    for ch in name:
        if ch in WIN_BAD_CHARS:
            return f"文件名不能包含字符「{ch}」"
    if name.endswith(" ") or name.endswith("."):
        return "文件名不能以空格或点结尾"
    if name.split(".")[0].upper() in WIN_RESERVED:
        return "这是 Windows 保留文件名"
    if len(name) > 200:
        return "文件名过长（超过 200 字符）"
    return ""


def invalid_relative_reason(rel: str) -> str:
    """校验相对路径的每一段，返回第一个不可用原因。"""
    rel = (rel or "").replace("\\", "/")
    for part in rel.split("/"):
        if part in (".", ".."):
            return "路径不能包含「.」或「..」"
        if not part:
            continue
        reason = invalid_filename_reason(part)
        if reason:
            return f"「{part}」：{reason}"
    return ""


def sanitize_filename(name: str) -> str:
    name = name.replace("\\", "/")
    name = os.path.basename(name).replace("\x00", "").strip()
    return name or "unnamed"


def sanitize_relative_path(rel: str) -> str:
    rel = rel.replace("\\", "/")
    parts = [p for p in rel.split("/") if p and p not in (".", "..")]
    return "/".join(parts)


def is_hidden(name: str, path: str | None = None) -> bool:
    """点文件，或 Windows 的隐藏/系统属性文件。"""
    if name.startswith("."):
        return True
    if path and os.name == "nt":
        try:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs != -1 and (attrs & 0x2 or attrs & 0x4):
                return True
        except Exception:
            pass
    return False


def is_text_file(name: str) -> bool:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ext in TEXT_EXTS


def parse_range(header: str, file_size: int):
    if not header or not header.strip().startswith("bytes="):
        return None
    h = header.strip()[6:]
    if "," in h:
        h = h.split(",", 1)[0].strip()
    if "-" not in h:
        return None
    a, b = h.split("-", 1)
    try:
        if a and b:
            start, end = int(a), int(b)
        elif a:
            start, end = int(a), file_size - 1
        elif b:
            suffix = int(b)
            start, end = max(0, file_size - suffix), file_size - 1
        else:
            return None
    except ValueError:
        return None
    if start < 0 or end < start or start >= file_size:
        return "invalid"
    return (start, min(end, file_size - 1))


# ---------- SVG 图标（内联到列表） ----------
_ICON_PATHS = {
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="m21 16-5-5L5 20"/>',
    "video": '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
    "audio": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "archive": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M12 3v4M12 11v4M12 19v2"/>',
    "code": '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
    "doc": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
    "pdf": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h6"/>',
    "text": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h6"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
}

ICON_CATEGORIES = list(_ICON_PATHS.keys())


def icon_svg(category: str, size: int = 20) -> str:
    path = _ICON_PATHS.get(category, _ICON_PATHS["file"])
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" '
            f'fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{path}</svg>')