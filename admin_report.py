"""后台“服务信息”数据组装（与 HTTP 层解耦）。"""

import os
import shutil



def info_payload(handler, cache_stats):
    return {
        "mounts": handler.mounts.public_list(),
        "port": handler.cfg.port,
        "mdns": (handler.mdns.url
                 if handler.mdns and handler.mdns.info else ""),
        "user_count": len(handler.users_db.list_users()),
        "share_count": len(handler.shares.list()),
        "trash": handler.trash.stats() if handler.trash else {},
        "cache": cache_stats(),
        "thumbs": (handler.thumbs.snapshot()
                   if getattr(handler, "thumbs", None) else {}),
        "session_count": len(handler.users_db.list_sessions()),
        "webdav": bool(getattr(handler.cfg, "webdav_enabled", True)),
        "base_url": handler._public_base_url(),
        "dav_url": handler._public_base_url() + "/dav/",
        "warnings": _warnings(handler),
    }


def _warnings(handler):
    out = []
    cfg = handler.cfg
    if not getattr(cfg, "lan_only", True):
        out.append("局域网限制已关闭，公网地址也可能访问，请确认路由器没有端口映射")
    if not getattr(cfg, "backup_interval_hours", 0):
        out.append("未开启定时备份，建议在设置里填 NAS/UNC 备份目录和间隔")
    users = handler.users_db.list_users()
    if users and all(u.get("role") == "admin" for u in users):
        out.append("所有账号都是管理员，建议至少加一个只读/可读写账号")
    try:
        root = cfg.share_dir or "."
        free = shutil.disk_usage(root).free
        if free < 5 * 1024 ** 3:
            out.append("共享盘剩余空间不足 5 GB（%.1f GB）" % (free / 1024 ** 3))
    except OSError:
        pass
    return out
