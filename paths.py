"""程序数据目录：打包成 exe 后写在 exe 旁边，源码运行时写在脚本目录。"""
import os
import sys


def app_dir() -> str:
    override = os.environ.get("LANSHARE_DATA_DIR", "").strip()
    if override:
        return os.path.abspath(override)
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = app_dir()


def data_path(name: str) -> str:
    return os.path.join(APP_DIR, name)
