"""入口：--server / --add-user / --list-users / 默认 GUI。"""
import argparse
import getpass
import os
import queue
import sys

from version import VERSION


def _fix_windowed_stdout():
    """windowed exe 里 stdout 是 None，print 会炸；顺便把服务端输出写进日志。"""
    import os
    import sys
    for _name in ("stdout", "stderr"):
        _s = getattr(sys, _name, None)
        if _s is not None:
            try:
                _s.reconfigure(errors="replace")
            except Exception:
                pass
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        from paths import data_path
        log_path = data_path("server.log")
        stream = open(log_path, "a", encoding="utf-8", buffering=1)
    except OSError:
        stream = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def _redirect_log(path):
    """服务端模式：把 stdout/stderr 固定写到文件，便于无窗口运行。"""
    try:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        stream = open(path, "a", encoding="utf-8", buffering=1)
    except OSError as exc:
        print(f"[LanShare] 无法写日志 {path}: {exc}")
        return
    sys.stdout = stream
    sys.stderr = stream
    print(f"[LanShare] 日志已写入 {path}")


def main():
    p = argparse.ArgumentParser(description=f"LanShare {VERSION}  (c) Chengling")
    p.add_argument("--server", action="store_true", help="纯服务端模式")
    p.add_argument("--data-dir", metavar="DIR",
                   help="数据目录（配置/账号/回收站/日志），默认 exe 所在目录")
    p.add_argument("--log-file", metavar="FILE",
                   help="服务端日志文件，默认无窗口时写 server.log")
    p.add_argument("--add-user", metavar="USER", help="添加用户")
    p.add_argument("--password", help="密码（不填则交互输入）")
    p.add_argument("--role", default="viewer", choices=["admin", "viewer"])
    p.add_argument("--list-users", action="store_true")
    p.add_argument("--share", metavar="DIR",
                   help="服务端模式：临时指定共享目录（覆盖配置里的默认位置）")
    p.add_argument("--port", type=int,
                   help="服务端模式：临时指定端口")
    args = p.parse_args()

    if args.data_dir:
        os.environ["LANSHARE_DATA_DIR"] = os.path.abspath(args.data_dir)
    if args.log_file:
        _redirect_log(args.log_file)
    else:
        _fix_windowed_stdout()

    if not (args.add_user or args.list_users):
        print(f"LanShare {VERSION}  ·  (c) Chengling")
    if args.add_user:
        return _add_user(args)
    if args.list_users:
        return _list_users()
    if args.server:
        return _run_server(share=args.share, port=args.port)
    return _run_gui()


def _add_user(args):
    from users import UserDB
    db = UserDB()
    pwd = args.password
    if not pwd:
        pwd = getpass.getpass("密码: ")
        pwd2 = getpass.getpass("确认: ")
        if pwd != pwd2:
            print("两次密码不一致")
            sys.exit(1)
    try:
        db.create_user(args.add_user, pwd, args.role)
        print(f"已添加用户 {args.add_user} ({args.role})")
    except ValueError as e:
        print(f"错误: {e}")
        sys.exit(1)


def _list_users():
    from users import UserDB
    db = UserDB()
    users = db.list_users()
    if not users:
        print("暂无用户")
        return
    print(f"{'ID':>4}  {'用户名':<20} {'角色':<8} 创建时间")
    for u in users:
        print(f"{u['id']:>4}  {u['username']:<20} {u['role']:<8} {u['created_at']}")


def _run_server(share=None, port=None):
    import os

    from audit import AuditLog
    from cleanup import CleanupWorker
    from config import Config
    from mdns import local_ip, resolve
    from server import create_server, UPLOAD_TMP, THUMB_TMP, ZIP_TMP, stop_server
    from share import ShareManager
    from users import UserDB

    cfg = Config.load()
    if share:
        share = os.path.abspath(share)
        os.makedirs(share, exist_ok=True)
        cfg.share_dir = share
        from mounts import set_default_path
        cfg.mounts = set_default_path(cfg.mounts, share)
    if port:
        cfg.port = int(port)
    users_db = UserDB()
    if not users_db.has_users():
        pwd = users_db.ensure_admin()
        print(f"[LanShare] 已自动创建管理员账号: admin / {pwd}")
        print("[LanShare] 请尽快登录 /admin 修改密码")

    logs = queue.Queue(maxsize=10000)
    if not cfg.audit_hmac_key:
        cfg.audit_hmac_key = os.urandom(32).hex()
        cfg.save()
    audit = AuditLog(enabled=cfg.audit_enabled, sign_key=cfg.audit_hmac_key)
    shares = ShareManager()
    try:
        httpd = create_server(cfg, logs, audit, users_db, shares)
    except OSError as e:
        msg = str(e)
        if "证书" in msg or "cert" in msg.lower():
            print(f"[LanShare] HTTPS 启动失败：{msg}")
        else:
            print(f"[LanShare] 启动失败：端口 {cfg.port} 可能被占用（{e}）")
        sys.exit(1)
    CleanupWorker.start_once(
        upload_dir=UPLOAD_TMP, zip_dir=ZIP_TMP, thumb_dir=THUMB_TMP,
        interval=cfg.cleanup_interval_minutes * 60,
        upload_ttl=cfg.upload_tmp_ttl_hours * 3600,
        zip_ttl=cfg.zip_tmp_ttl_hours * 3600,
    )

    scheme = "https" if getattr(cfg, "tls_enabled", False) else "http"
    alias = f"{scheme}://{cfg.mdns_hostname}.local:{cfg.port}/"
    ip_url = f"{scheme}://{local_ip()}:{cfg.port}/"
    if cfg.use_mdns and resolve(f"{cfg.mdns_hostname}.local", cfg.port):
        print(f"[LanShare] {alias}")
        print(f"[LanShare] {ip_url}（备用）")
    else:
        print(f"[LanShare] {ip_url}")
        if cfg.use_mdns:
            print("[LanShare] 本机解析不了 .local，已优先使用 IP")
    if getattr(cfg, "tls_enabled", False):
        print("[LanShare] HTTPS 已启用（自签证书浏览器会提示不安全）")
    for m in httpd.mounts.all():
        flag = {"ro": " [只读]", "drop": " [投递箱]"}.get(m.mode, "")
        print(f"[LanShare] 挂载 {m.label}{flag}: {m.path}")
    if getattr(cfg, "webdav_enabled", True):
        print(f"[LanShare] WebDAV: {scheme}://{local_ip()}:{cfg.port}/dav/")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[LanShare] 正在停止...")
    finally:
        stop_server(httpd)


_SINGLE_MUTEX = None


def _acquire_single_instance() -> bool:
    """Windows 命名互斥体：避免两个 GUI 同时写配置/数据库。"""
    global _SINGLE_MUTEX
    if os.name != "nt":
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        _SINGLE_MUTEX = kernel32.CreateMutexW(
            None, False, "Local\\LanShare_GUI_SingleInstance_v1")
        return kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def _run_gui():
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("错误：当前 Python 没带 tkinter，请安装带 Tk 的 Python。")
        sys.exit(1)
    if not _acquire_single_instance():
        try:
            from tkinter import messagebox
            root = tkinter.Tk()
            root.withdraw()
            messagebox.showinfo(
                "LanShare",
                "LanShare 已经在运行。\n请从系统托盘打开，不要重复启动。")
            root.destroy()
        except Exception:
            pass
        return
    try:
        import qrcode  # noqa: F401
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        print("提示：缺少可选依赖（qrcode/pillow/pystray），二维码和托盘不可用。")

    from cleanup import CleanupWorker
    from config import Config
    from server import UPLOAD_TMP, THUMB_TMP, ZIP_TMP, configure_temp
    cfg = Config.load()
    configure_temp(cfg)
    CleanupWorker.start_once(
        upload_dir=UPLOAD_TMP, zip_dir=ZIP_TMP, thumb_dir=THUMB_TMP,
        interval=cfg.cleanup_interval_minutes * 60,
        upload_ttl=cfg.upload_tmp_ttl_hours * 3600,
        zip_ttl=cfg.zip_tmp_ttl_hours * 3600,
    )
    from gui import run
    try:
        run()
    except Exception:
        import traceback
        with open("lanshare_crash.log", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
