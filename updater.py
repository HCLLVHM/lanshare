"""桌面端更新检查与自动替换。

版本清单是普通 JSON（放在任意静态服务器上即可）：

    {
      "version": "4.4.0",
      "url": "https://example.com/LanShare.exe",
      "sha256": "……",
      "notes": "这一版改了什么"
    }

配置里填 `update_url` 指向它。检查到新版本后，桌面端会在后台下载
exe、校验 sha256，然后写一个 update.bat：等当前进程退出后覆盖
exe 并重启。源码运行时只打开下载链接，不动文件。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

TIMEOUT = 8
UA = "LanShare-Updater/1.0"


class UpdateError(RuntimeError):
    pass


def parse_version(text) -> tuple:
    """"4.4.0" -> (4, 4, 0)；非法返回 (0,)。"""
    parts = re.findall(r"\d+", str(text or ""))
    return tuple(int(x) for x in parts[:4]) or (0,)


def is_newer(remote, local) -> bool:
    a, b = parse_version(remote), parse_version(local)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def fetch_manifest(url: str, timeout: int = TIMEOUT) -> dict:
    if not url:
        raise UpdateError("未配置更新地址")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(512 * 1024)
    except Exception as exc:                       # noqa: BLE001
        raise UpdateError(f"获取版本信息失败：{exc}") from exc
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except Exception as exc:                       # noqa: BLE001
        raise UpdateError(f"版本信息格式不正确：{exc}") from exc
    if not isinstance(data, dict) or not data.get("version"):
        raise UpdateError("版本信息缺少 version 字段")
    data.setdefault("url", "")
    data.setdefault("sha256", "")
    data.setdefault("notes", "")
    return data


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 256), b""):
            h.update(block)
    return h.hexdigest()


def download(url: str, dest: str, expected: str = "",
             timeout: int = 60, progress=None) -> str:
    """下载到 dest，校验 sha256；返回文件路径。"""
    if not url:
        raise UpdateError("版本信息里没有下载地址")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    tmp = dest + ".part"
    h = hashlib.sha256()
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, \
                open(tmp, "wb") as out:
            length = int(resp.headers.get("Content-Length") or 0)
            for block in iter(lambda: resp.read(1024 * 256), b""):
                out.write(block)
                h.update(block)
                total += len(block)
                if progress:
                    progress(total, length)
    except Exception as exc:                       # noqa: BLE001
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise UpdateError(f"下载失败：{exc}") from exc
    got = h.hexdigest()
    if expected and got.lower() != str(expected).strip().lower():
        os.remove(tmp)
        raise UpdateError("下载文件校验失败（sha256 不一致）")
    os.replace(tmp, dest)
    return dest


def install_bat(new_exe: str, target_exe: str, bat_path: str) -> str:
    """生成等待退出→覆盖→重启的批处理。路径都加引号。"""
    script = f"""@echo off
setlocal
timeout /t 1 /nobreak >nul
:wait
tasklist /FI "IMAGENAME eq {os.path.basename(target_exe)}" 2>nul | find /I "{os.path.basename(target_exe)}" >nul
if not errorlevel 1 (
  timeout /t 1 /nobreak >nul
  goto wait
)
copy /Y "{new_exe}" "{target_exe}" >nul
start "" "{target_exe}"
del "%~f0"
"""
    with open(bat_path, "w", encoding="gbk", errors="replace") as f:
        f.write(script)
    return bat_path


def apply_update(exe_path: str, manifest: dict, workdir: str) -> str:
    """下载并生成更新脚本；返回 bat 路径（调用方随后退出程序）。"""
    url = manifest.get("url") or ""
    new_exe = os.path.join(workdir, "LanShare.update.exe")
    download(url, new_exe, manifest.get("sha256") or "")
    bat = os.path.join(workdir, "apply-update.bat")
    return install_bat(new_exe, exe_path, bat)


def launch_bat(bat_path: str) -> None:
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | \
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([bat_path], shell=False, creationflags=flags,
                     close_fds=True)


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def workdir() -> str:
    d = os.path.join(tempfile.gettempdir(), "lanshare-update")
    os.makedirs(d, exist_ok=True)
    return d
