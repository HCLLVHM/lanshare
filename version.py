"""LanShare 版本信息（唯一来源）。"""

APP_NAME = "LanShare"
VERSION = "4.33.0"
BUILD = "2026-12-07"
CHANNEL = "stable"


def info():
    return {"name": APP_NAME, "version": VERSION, "build": BUILD,
            "channel": CHANNEL}
