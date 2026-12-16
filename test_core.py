"""核心逻辑测试。"""
import json
import os
import pytest
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from auth import ConnectionLimiter, LoginThrottle, RateLimiter
from utils import (classify_file, invalid_filename_reason,
                   invalid_relative_reason, is_hidden, is_text_file, parse_range,
                   safe_path, sanitize_filename, sanitize_relative_path)


def test_safe_path_blocks_traversal():
    with tempfile.TemporaryDirectory() as base:
        os.makedirs(os.path.join(base, "sub"))
        assert safe_path(base, "sub/file.txt") is not None
        assert safe_path(base, "../etc/passwd") is None
        assert safe_path(base, "sub/../../etc") is None
        sneaky = os.path.join(base + "X", "file")
        os.makedirs(os.path.dirname(sneaky), exist_ok=True)
        assert safe_path(base, "../" + os.path.basename(base) + "X/file") is None


def test_safe_path_rejects_absolute_and_nul():
    with tempfile.TemporaryDirectory() as base:
        # URL 形式的 "/a/b" 会被当成 base 内的相对路径
        inside = safe_path(base, "/etc/passwd")
        assert inside is not None and inside.startswith(os.path.realpath(base))
        assert safe_path(base, "C:\\Windows\\win.ini") is None
        assert safe_path(base, "a\x00b") is None
        assert safe_path(base, "") is not None


def test_parse_range():
    assert parse_range("", 100) is None
    assert parse_range("bytes=0-9", 100) == (0, 9)
    assert parse_range("bytes=10-", 100) == (10, 99)
    assert parse_range("bytes=-20", 100) == (80, 99)
    assert parse_range("bytes=200-300", 100) == "invalid"
    assert parse_range("bytes=30-20", 100) == "invalid"
    assert parse_range("bytes=0-0,10-20", 100) == (0, 0)


def test_login_throttle():
    t = LoginThrottle(max_attempts=3, window=60, lockout=60)
    for _ in range(2):
        t.failure("1.2.3.4")
    assert not t.is_locked("1.2.3.4")
    t.failure("1.2.3.4")
    assert t.is_locked("1.2.3.4")
    t.success("1.2.3.4")
    assert not t.is_locked("1.2.3.4")


def test_rate_limiter():
    rl = RateLimiter(bytes_per_second=1024)
    assert rl.wait_seconds("1.1.1.1", 100) == 0.0
    assert rl.wait_seconds("1.1.1.1", 10 ** 9) > 0


def test_rate_limiter_steady_state():
    rl = RateLimiter(bytes_per_second=1024 * 1024)
    burst = rl.burst
    assert rl.wait_seconds("ip", burst) == 0.0
    # 连续超发时等待时间应稳定在"欠账 / 速率"，不会越算越大
    waits = [rl.wait_seconds("ip", burst) for _ in range(5)]
    assert all(abs(w - burst / (1024 * 1024)) < 0.05 for w in waits)


def test_connection_limiter():
    cl = ConnectionLimiter(max_per_ip=2)
    assert cl.acquire("a")
    assert cl.acquire("a")
    assert not cl.acquire("a")
    cl.release("a")
    assert cl.acquire("a")


def test_sanitize():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_relative_path("a/../b/./c") == "a/b/c"
    assert sanitize_relative_path("../../x") == "x"


def test_classify_file():
    assert classify_file("a.PNG") == "image"
    assert classify_file("dir", is_dir=True) == "folder"
    assert classify_file("main.py") == "code"
    assert classify_file("movie.mp4") == "video"
    assert classify_file("report.pdf") == "pdf"
    assert classify_file("notes.md") == "text"
    assert classify_file("weird.xyz") == "file"
    assert is_text_file("readme.md")
    assert not is_text_file("photo.jpg")


def test_user_db():
    from users import UserDB
    with tempfile.TemporaryDirectory() as td:
        db = UserDB(os.path.join(td, "u.db"))
        assert not db.has_users()
        db.create_user("alice", "secret123", "admin")
        assert db.has_users()
        user = db.verify("alice", "secret123")
        assert user and user["role"] == "admin"
        assert db.verify("alice", "wrong") is None
        token = db.create_session(user["id"], 60)
        s = db.verify_session(token)
        assert s and s["username"] == "alice"
        db.revoke_session(token)
        assert db.verify_session(token) is None
        try:
            db.create_user("alice", "other", "viewer")
            assert False, "应抛出重复用户名"
        except ValueError:
            pass
        db.update_role(user["id"], "viewer")
        assert db.list_users()[0]["role"] == "viewer"
        db.close()


def test_users_change_password():
    from users import UserDB
    with tempfile.TemporaryDirectory() as td:
        db = UserDB(os.path.join(td, "u.db"))
        db.create_user("bob", "secret1", "viewer")
        user = db.verify("bob", "secret1")
        assert user
        db.change_password(user["id"], "secret2")
        assert db.verify("bob", "secret2")
        assert db.verify("bob", "secret1") is None
        db.close()


def test_user_sessions_list_and_revoke():
    from users import UserDB
    with tempfile.TemporaryDirectory() as td:
        db = UserDB(os.path.join(td, "u.db"))
        db.create_user("sess", "secret1", "admin")
        user = db.verify("sess", "secret1")
        db.create_session(user["id"], 60, ip="1.2.3.4")
        db.create_session(user["id"], 60, ip="5.6.7.8")
        items = db.list_sessions()
        assert len(items) == 2
        assert {i["ip"] for i in items} == {"1.2.3.4", "5.6.7.8"}
        assert db.revoke_session_hash(items[0]["token_hash"]) is True
        assert len(db.list_sessions()) == 1
        db.close()


def test_gui_ui_strings_translated():
    """桌面端所有可见文案（text/placeholder/标题/弹窗/T）都要有英文和越南语。"""
    import ast
    import re as _re
    import i18n

    cjk = _re.compile(r"[\u4e00-\u9fff]")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui.py")
    tree = ast.parse(open(path, encoding="utf-8").read())
    strings = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = getattr(fn, "attr", None) or getattr(fn, "id", None) or ""
        kws = {k.arg: k.value for k in node.keywords if k.arg}
        for key in ("text", "placeholder_text", "label"):
            v = kws.get(key)
            if isinstance(v, ast.Constant) and isinstance(v.value, str) \
                    and cjk.search(v.value):
                strings.add(v.value)
        if name in ("showinfo", "showwarning", "showerror", "askyesno",
                    "askokcancel"):
            for arg in node.args:
                if isinstance(arg, ast.Constant) and \
                        isinstance(arg.value, str) and cjk.search(arg.value):
                    strings.add(arg.value)
        if name in ("title", "T") and node.args and \
                isinstance(node.args[0], ast.Constant) and \
                isinstance(node.args[0].value, str) and \
                cjk.search(node.args[0].value):
            strings.add(node.args[0].value)
    missing = {lang: sorted(s for s in strings if i18n.tr(s, lang) == s)
               for lang in ("en", "vi")}
    assert not missing["en"], f"缺英文: {missing['en'][:6]}"
    assert not missing["vi"], f"缺越南语: {missing['vi'][:6]}"


def test_upload_store_hash_and_cleanup():
    import upload_store as up
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, "cache")
        os.makedirs(tmp)
        target = os.path.join(td, "share")
        os.makedirs(target)
        f = os.path.join(target, "a.bin")
        with open(f, "wb") as fh:
            fh.write(b"hello")
        sha = up.hash_file(f)
        up.remember_hash(tmp, sha, f, 5)
        assert up.find_hash(tmp, sha, 5) == os.path.abspath(f)
        assert up.find_hash(tmp, sha, 6) is None
        # 过期分片暂存目录清理
        stage = os.path.join(target, up.STAGE_DIRNAME, "abc123")
        os.makedirs(stage)
        with open(os.path.join(stage, "x.part"), "wb") as fh:
            fh.write(b"x")
        up.bind_index(tmp, "abc123", stage)
        assert up.upload_dir(tmp, "abc123") == stage
        assert up.cleanup_index(tmp, older_than=0) >= 1
        assert not os.path.isdir(stage)
        assert not os.path.exists(up.stage_index(tmp, "abc123"))


def test_upload_store_cleanup_hashes():
    import upload_store as up
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, "cache")
        os.makedirs(tmp)
        keep = os.path.join(td, "keep.bin")
        with open(keep, "wb") as f:
            f.write(b"x")
        up.remember_hash(tmp, "a" * 64, keep, 1)
        up.remember_hash(tmp, "b" * 64, os.path.join(td, "gone.bin"), 1)
        assert up.cleanup_hashes(tmp) >= 1
        assert up.find_hash(tmp, "a" * 64, 1) == os.path.abspath(keep)
        assert up.find_hash(tmp, "b" * 64, 1) is None


def test_activity_bus():
    from activity import ActivityBus
    bus = ActivityBus(max_clients=2)
    q = bus.subscribe()
    assert q is not None
    bus.publish(action="upload", name="a.txt", size=3)
    ev = q.get(timeout=1)
    assert ev["action"] == "upload" and ev["name"] == "a.txt"
    q2 = bus.subscribe()
    q3 = bus.subscribe()
    assert q2 is not None and q3 is None
    bus.unsubscribe(q2)
    q4 = bus.subscribe()
    assert q4 is not None
    for item in (q, q4):
        bus.unsubscribe(item)


def test_backup_and_audit_stats():
    import backup
    import json
    from datetime import date
    with tempfile.TemporaryDirectory() as td:
        cfg = os.path.join(td, "cfg.json")
        open(cfg, "w", encoding="utf-8").write("{}")
        audit = os.path.join(td, "audit.jsonl")
        today = date.today().isoformat()
        with open(audit, "w", encoding="utf-8") as f:
            for act in ("upload", "download", "share_create", "delete"):
                f.write(json.dumps({"time": today + "T10:00:00",
                                    "action": act, "user": "u",
                                    "size": 10}) + "\n")
        data = backup.build_zip(config_file=cfg, audit_file=audit)
        import io as _io
        import zipfile as _zip
        names = _zip.ZipFile(_io.BytesIO(data)).namelist()
        assert "server_config.json" in names and "audit.jsonl" in names
        from audit import AuditLog
        log = AuditLog(audit, enabled=True)
        st = log.stats(7)
        assert len(st["days"]) == 7
        total = st["days"][-1]
        assert total["uploads"] == 1 and total["downloads"] == 1
        assert total["shares"] == 1 and total["deletes"] == 1
        out = backup.create_backup(td, config_file=cfg, audit_file=audit,
                                   keep=2)
        assert os.path.isfile(out)


def test_set_default_path():
    from mounts import set_default_path
    out = set_default_path([], "/tmp/a")
    assert out[0]["alias"] == "" and out[0]["mode"] == "rw"
    assert os.path.basename(out[0]["path"]) == "a"
    mounts = [{"alias": "", "path": "/tmp/old", "mode": "ro"},
              {"alias": "doc", "path": "/tmp/doc", "mode": "rw"}]
    out = set_default_path(mounts, "/tmp/new")
    assert os.path.basename(out[0]["path"]) == "new"
    assert out[0]["mode"] == "ro"            # 保留原模式
    assert out[1]["alias"] == "doc"          # 其他挂载不动
    assert mounts[0]["path"] == "/tmp/old"   # 不改原列表


def test_config_defaults():
    from config import Config
    cfg = Config()
    assert cfg.require_login is True          # 默认必须登录
    assert cfg.webdav_enabled is True
    assert cfg.language == "zh"
    assert cfg.trash_days == 30
    assert cfg.trash_max_mb == 5120


def test_user_rename():
    from users import UserDB
    with tempfile.TemporaryDirectory() as td:
        db = UserDB(os.path.join(td, "u.db"))
        db.create_user("old", "secret1", "viewer")
        db.create_user("other", "secret1", "viewer")
        user = db.verify("old", "secret1")
        db.rename_user(user["id"], "new")
        assert db.verify("new", "secret1") is not None
        assert db.verify("old", "secret1") is None
        try:
            db.rename_user(user["id"], "other")
            assert False, "重名应失败"
        except ValueError:
            pass
        db.close()


def test_rate_window_helpers():
    from datetime import datetime
    from ratelimit import effective_rate_mbps, in_window, parse_hhmm
    assert parse_hhmm("08:00") is not None
    assert parse_hhmm("8:0") is not None
    assert parse_hhmm("25:00") is None
    assert parse_hhmm("abc") is None
    night_start, night_end = parse_hhmm("23:00"), parse_hhmm("08:00")
    assert in_window(datetime(2026, 1, 1, 23, 30).time(),
                     night_start, night_end)
    assert in_window(datetime(2026, 1, 1, 3, 0).time(),
                     night_start, night_end)
    assert not in_window(datetime(2026, 1, 1, 12, 0).time(),
                         night_start, night_end)

    class Cfg:
        rate_limit_mbps = 20
        rate_night_mbps = 5
        rate_night_start = "23:00"
        rate_night_end = "08:00"

    cfg = Cfg()
    assert effective_rate_mbps(cfg, datetime(2026, 1, 1, 12, 0)) == 20
    assert effective_rate_mbps(cfg, datetime(2026, 1, 1, 2, 0)) == 5
    cfg.rate_night_mbps = 0
    assert effective_rate_mbps(cfg, datetime(2026, 1, 1, 2, 0)) == 20


def test_rate_limiter_set_rate():
    from auth import RateLimiter
    rl = RateLimiter(bytes_per_second=1024 * 1024)
    assert rl.wait_seconds("ip", rl.burst) == 0.0
    rl.set_rate(0)
    assert rl.wait_seconds("ip", 10 ** 9) == 0.0
    rl.set_rate(1024 * 1024)
    assert rl.wait_seconds("ip", 10 ** 9) > 0


def test_tls_requires_valid_cert():
    import tls
    with tempfile.TemporaryDirectory() as td:
        try:
            tls.make_context(os.path.join(td, "no.crt"),
                             os.path.join(td, "no.key"))
        except OSError as e:
            assert "证书" in str(e) or "不存在" in str(e)
        else:
            raise AssertionError("缺少证书时应抛 OSError")


def test_tls_generate_or_hint():
    import tls
    try:
        import cryptography  # noqa: F401
        has_crypto = True
    except ImportError:
        has_crypto = False
    with tempfile.TemporaryDirectory() as td:
        cert = os.path.join(td, "c.crt")
        key = os.path.join(td, "c.key")
        if has_crypto:
            assert tls.ensure_cert(cert, key, "localhost")
            assert os.path.exists(cert) and os.path.exists(key)
            ctx = tls.make_context(cert, key)
            assert ctx is not None
        else:
            try:
                tls.ensure_cert(cert, key)
                raise AssertionError("没有 cryptography 时应提示安装")
            except RuntimeError as e:
                assert "cryptography" in str(e)


def test_audit_rotation_and_csv():
    from audit import AuditLog
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "audit.jsonl")
        al = AuditLog(path=path, max_bytes=300)
        for i in range(40):
            al.write("1.1.1.1", "test", f"t{i}")
        assert os.path.exists(path + ".1")
        csv_text = al.export_csv()
        assert "time,user,ip,action,target,result" in csv_text
        assert "test" in csv_text
        assert len(al.read_lines(10)) <= 10


def test_audit_export_hmac_signature():
    from audit import AuditLog
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "audit.jsonl")
        unsigned = AuditLog(path=path).sign_export(b"abc")
        assert unsigned == ""
        signed = AuditLog(path=path, sign_key="k-secret").sign_export(b"abc")
        assert signed.startswith("sha256=") and len(signed) == 71
        assert signed == AuditLog(path=path, sign_key="k-secret").sign_export(b"abc")
        assert signed != AuditLog(path=path, sign_key="other").sign_export(b"abc")


def test_audit_chain_verify_and_tamper():
    from audit import AuditLog
    import json as _json
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "audit.jsonl")
        al = AuditLog(path=path)
        for i in range(8):
            al.write("1.1.1.1", "test", f"t{i}")
        report = al.verify()
        assert report["ok"] and report["checked"] == 8, report
        lines = open(path, encoding="utf-8").read().splitlines()
        entry = _json.loads(lines[4])
        entry["target"] = "tampered"
        lines[4] = _json.dumps(entry, ensure_ascii=False)
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        report = AuditLog(path=path).verify()
        assert not report["ok"] and report["first_bad"] == 5, report


def test_ldap_config_and_disabled_guard():
    import ldap_auth
    from types import SimpleNamespace
    cfg = SimpleNamespace(ldap_enabled=False, ldap_url="", ldap_base_dn="")
    conf = ldap_auth.load_config(cfg)
    assert conf.enabled is False
    info, err = ldap_auth.authenticate("alice", "x", conf)
    assert info is None and "未启用" in err
    cfg.ldap_enabled = True
    cfg.ldap_url = "ldap://127.0.0.1:389"
    cfg.ldap_base_dn = "dc=example,dc=com"
    conf = ldap_auth.load_config(cfg)
    assert conf.enabled and conf.url.endswith(":389")
    assert ldap_auth._escape("a*b(c)") == "a\\2ab\\28c\\29"


def test_share_access_stats():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        sm = ShareManager(os.path.join(td, "shares.json"))
        info = sm.create("a.txt", 600)
        sm.mark_access(info["token"], "10.0.0.5")
        sm.mark_access(info["token"], "10.0.0.6")
        item = sm.list()[0]
        assert item["accesses"] == 2
        assert item["last_ip"] == "10.0.0.6"
        assert item["last_at"] > 0


def test_i18n_catalog():
    import i18n
    assert i18n.t("gui.btn.start", "zh") == "启动服务"
    assert i18n.t("gui.btn.start", "en") == "Start"
    assert i18n.t("gui.btn.start", "vi") == "Khởi động"
    assert i18n.t("no.such.key", "en") == "no.such.key"
    assert i18n.norm_lang("en-US") == "en"
    assert i18n.norm_lang("fr") == "zh"
    html = "<b>上传文件</b> 分享链接已创建"
    assert "Upload files" in i18n.localize_html(html, "en")
    assert "Tải tệp lên" in i18n.localize_html(html, "vi")
    assert i18n.localize_html(html, "zh") == html
    assert i18n.tr("分享链接已创建", "en") == "Share link created"
    assert i18n.tr("不存在的短语", "en") == "不存在的短语"


def test_mount_manager_split_and_resolve():
    from mounts import MountManager
    with tempfile.TemporaryDirectory() as td:
        a = os.path.join(td, "a")
        b = os.path.join(td, "b")
        os.makedirs(os.path.join(a, "sub"))
        os.makedirs(b)
        mm = MountManager([
            {"alias": "", "path": a, "mode": "rw"},
            {"alias": "资料", "path": b, "mode": "ro"},
        ], a)
        assert mm.need_chooser() is True
        mount, rel = mm.split("sub/x.txt")
        assert mount.alias == "" and rel == "sub/x.txt"
        mount, rel = mm.split("资料/2024/x.txt")
        assert mount.alias == "资料" and rel == "2024/x.txt"
        assert mm.resolve("sub/x.txt") is not None
        assert mm.resolve("资料/../a/x.txt") is None      # 不能靠 .. 跨挂载
        assert mm.vpath_of_local(os.path.join(b, "z.txt")) == "资料/z.txt"
        assert mm.vpath(mm.get("资料"), "2024/x") == "资料/2024/x"
        assert mm.mount_of("资料/a.txt").mode == "ro"
        assert mm.mount_of("other.txt").alias == ""


def test_mount_alias_validation():
    from mounts import alias_error, sanitize_alias
    assert sanitize_alias(" 资料 ") == "资料"
    assert alias_error("资料") == ""
    assert alias_error("__share__") != ""
    assert alias_error("a/b") != ""
    assert alias_error(".hidden") != ""
    assert alias_error("x" * 30) != ""


def test_trash_move_and_restore():
    from mounts import MountManager
    from trash import Trash
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "share")
        os.makedirs(os.path.join(root, "docs"))
        mm = MountManager([{"alias": "", "path": root, "mode": "rw"}], root)
        target = os.path.join(root, "docs", "a.txt")
        with open(target, "w", encoding="utf-8") as f:
            f.write("hello")
        tr = Trash(os.path.join(td, "trash"), days=30, max_mb=5)
        item = tr.move_in(target, "docs/a.txt", "bob", "1.2.3.4")
        assert not os.path.exists(target)
        assert tr.stats()["count"] == 1
        assert tr.list()[0]["deleted_by"] == "bob"
        restored = tr.restore(item["id"], mm)
        assert os.path.exists(restored)
        with open(restored, encoding="utf-8") as f:
            assert f.read() == "hello"
        assert tr.stats()["count"] == 0


def test_trash_restore_conflict_and_purge():
    from mounts import MountManager
    from trash import Trash
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "share")
        os.makedirs(root)
        mm = MountManager([{"alias": "", "path": root, "mode": "rw"}], root)
        p = os.path.join(root, "n.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("1")
        tr = Trash(os.path.join(td, "trash"), days=30, max_mb=5)
        item = tr.move_in(p, "n.txt")
        with open(p, "w", encoding="utf-8") as f:   # 同名又被创建
            f.write("2")
        restored = tr.restore(item["id"], mm)
        assert os.path.basename(restored) == "n_1.txt"
        item2 = tr.move_in(restored, "n.txt")
        assert tr.delete(item2["id"]) is True
        assert tr.stats()["count"] == 0


def test_trash_max_size_purge():
    from trash import Trash
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, "share")
        os.makedirs(root)
        tr = Trash(os.path.join(td, "trash"), days=30, max_mb=0.001)  # 1KB
        for i in range(3):
            p = os.path.join(root, f"f{i}.bin")
            with open(p, "wb") as f:
                f.write(b"x" * 900)
            tr.move_in(p, f"f{i}.bin")
            tr.auto_purge()
        assert tr.stats()["bytes"] <= 1024


def test_share_manager():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        sm = ShareManager(os.path.join(td, "shares.json"))
        info = sm.create("a/b.txt", 3600, password="x", max_downloads=2)
        token = info["token"]
        assert sm.get(token) is not None
        sm.consume(token)
        sm.consume(token)
        assert sm.consume(token) is None
        info2 = sm.create("c.txt", 1)
        time.sleep(1.1)
        assert sm.get(info2["token"]) is None


def test_share_views_and_downloads_are_independent():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        sm = ShareManager(os.path.join(td, "shares.json"))
        info = sm.create("a.txt", 3600, max_downloads=2, max_views=2)
        token = info["token"]
        assert info["max_views"] == 2 and info["views"] == 0
        assert sm.consume_view(token)["views"] == 1
        assert sm.consume_view(token)["views"] == 2
        assert sm.consume_view(token) is None
        # 查看额度用完不影响下载额度
        assert sm.consume(token)["downloads"] == 1


def test_share_password_hashed_and_verified():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "shares.json")
        sm = ShareManager(path)
        info = sm.create("secret.txt", 3600, password="pa55")
        assert info["has_password"] is True
        assert "password" not in info and "password_hash" not in info
        assert sm.verify_password(info["token"], "pa55")
        assert not sm.verify_password(info["token"], "bad")
        assert not sm.verify_password(info["token"], "")
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        assert "pa55" not in raw


def test_share_password_migrates_plaintext():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "shares.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"tok123abc": {"path": "x.txt", "expires": time.time() + 600,
                                     "password": "old", "max_downloads": 0,
                                     "downloads": 0, "owner": "",
                                     "created": time.time()}}, f)
        sm = ShareManager(path)
        assert sm.verify_password("tok123abc", "old")
        with open(path, "r", encoding="utf-8") as f:
            assert '"password"' not in f.read()


def test_share_list_hides_secrets():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as td:
        sm = ShareManager(os.path.join(td, "shares.json"))
        sm.create("a.txt", 600, password="p", max_downloads=3, owner="bob")
        items = sm.list()
        assert items and items[0]["has_password"] is True
        assert items[0]["remaining"] == 3
        assert "password_hash" not in items[0]


def test_render_index_escapes_filenames():
    from templates import render_index
    items = [{
        "name": 'a"b<script>.txt', "is_dir": False, "size": 1, "size_str": "1 B",
        "mtime": "2024-01-01 00:00", "raw_mtime": 0, "icon": "text",
        "category": "text", "rel_path": "",
    }]
    html = render_index("t", "s", "crumbs", items, "/", False, 1, "1 B",
                        False, "light", "<u>", True, True)
    assert "&lt;script&gt;" in html
    assert 'data-name="a&quot;b&lt;script&gt;.txt"' in html


def test_render_index_share_guest_has_no_upload_ui():
    from templates import render_index
    items = [{
        "name": "x.png", "is_dir": False, "size": 1, "size_str": "1 B",
        "mtime": "-", "raw_mtime": 0, "icon": "image", "category": "image",
        "rel_path": "sub",
    }]
    html = render_index("t", "s", "crumbs", items, "/__share__/tok/", True, 1,
                        "1 B", True, "light", "访客", False, False,
                        guest=True, share_token="tok")
    assert 'id="dropZone"' not in html
    assert 'id="batchDelete"' not in html
    assert "?s=tok" in html


def test_user_quota_accounting():
    from users import UserDB
    with tempfile.TemporaryDirectory() as tmp:
        db = UserDB(os.path.join(tmp, "users.db"))
        db.create_user("worker", "pass123", "viewer", quota_mb=2)
        users = db.list_users()
        uid = [u for u in users if u["username"] == "worker"][0]["id"]
        info = db.quota_info(uid)
        assert info["quota_mb"] == 2
        assert info["quota_bytes"] == 2 * 1024 * 1024
        assert info["used"] == 0
        db.record_file(uid, "a/b.bin", 1024)
        db.record_file(uid, "a/c.bin", 2048)
        assert db.usage(uid) == 3072
        db.record_file(uid, "a/b.bin", 512)  # 同路径覆盖
        assert db.usage(uid) == 2560
        db.drop_path("a")
        assert db.usage(uid) == 0
        db.set_quota(uid, 0)
        assert db.quota_info(uid)["quota_bytes"] == 0
        assert [u for u in db.list_users() if u["id"] == uid][0]["quota_mb"] == 0
        db.close()

def test_share_permanent_and_one_time():
    from share import ShareManager
    with tempfile.TemporaryDirectory() as tmp:
        m = ShareManager(os.path.join(tmp, "shares.json"))
        perm = m.create("a/b.txt", 0)
        assert perm["permanent"] is True
        assert perm["expires"] == 0
        assert m.get(perm["token"]) is not None
        assert any(x["token"] == perm["token"] for x in m.list())
        once = m.create("a/b.txt", 3600, max_downloads=1)
        assert once["once"] is True
        assert m.consume(once["token"]) is not None
        assert m.consume(once["token"]) is None

def test_file_meta_tags_and_move():
    from filemeta import FileMeta, clean_tags
    assert clean_tags("a, b，c ,, a") == ["a", "b", "c"]
    assert clean_tags(["x", "x", "y"]) == ["x", "y"]
    assert len(clean_tags(["t%d" % i for i in range(20)])) == 8
    with tempfile.TemporaryDirectory() as tmp:
        m = FileMeta(os.path.join(tmp, "meta.json"))
        m.set("docs/a.txt", tags="合同, 2026", note="待审核")
        got = m.get("docs/a.txt")
        assert got["tags"] == ["合同", "2026"] and got["note"] == "待审核"
        assert m.revision >= 1
        m.move("docs/a.txt", "docs/b.txt")
        assert m.get("docs/a.txt")["tags"] == []
        assert m.get("docs/b.txt")["tags"] == ["合同", "2026"]
        m.drop("docs")
        assert m.get("docs/b.txt")["tags"] == []
        m.set("x.txt", tags="", note="")
        assert m.get("x.txt") == {"tags": [], "note": ""}


def test_update_version_compare(tmp_path):
    from updater import is_newer, install_bat, parse_version

    assert parse_version("4.4.0") == (4, 4, 0)
    assert parse_version("v5") == (5,)
    assert is_newer("4.4.1", "4.4.0")
    assert is_newer("5.0", "4.9.9")
    assert not is_newer("4.4", "4.4.0")
    assert not is_newer("4.3.9", "4.4.0")
    bat = install_bat("C:\\new\\LanShare.exe", "C:\\old\\LanShare.exe",
                      str(tmp_path / "apply.bat"))
    body = open(bat, "rb").read().decode("gbk", "replace")
    assert "LanShare.exe" in body and "copy /Y" in body



def test_roles_and_js_i18n_table(tmp_path):
    import json
    from users import UserDB
    from i18n import js_lang_table

    db = UserDB(str(tmp_path / "u.db"))
    db.ensure_admin("admin", "admin123")
    uid = db.create_user("ed", "ed123456", "editor")
    assert any(u["role"] == "editor" for u in db.list_users())
    try:
        db.create_user("bad", "bad123456", "superuser")
        raise AssertionError("invalid role accepted")
    except ValueError:
        pass

    table = json.loads(js_lang_table("en"))
    assert table["回收站"] and table["回收站"] != "回收站"
    assert "Trash is empty" in table.values()
    assert js_lang_table("zh") == "{}"
    db.close()


def test_dns_rewrite_sync(tmp_path):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import dns_sync
    from config import Config

    calls = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, obj, code=200):
            raw = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            calls.append((self.path, {}))
            self._send([
                {"domain": "lan.test", "answer": "10.0.0.9"}])

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            calls.append((self.path, body))
            if self.path.endswith("/rewrite/list"):
                self._send({"rules": [
                    {"domain": "lan.test", "answer": "10.0.0.9"}]})
            else:
                self._send({"ok": True})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cfg = Config()
        cfg.adguard_url = f"http://127.0.0.1:{srv.server_address[1]}"
        cfg.adguard_user = "u"
        cfg.adguard_password = "p"
        cfg.adguard_domain = "lan.test"
        ok, msg = dns_sync.sync_rewrite(cfg, ip="10.0.0.5")
        assert ok, msg
        assert any(p.endswith("/rewrite/delete") and
                   b.get("domain") == "lan.test" for p, b in calls)
        added = [b for p, b in calls if p.endswith("/rewrite/add")]
        assert added and added[-1]["answer"] == "10.0.0.5"
        ok, msg = dns_sync.sync_rewrite(cfg, ip="10.0.0.5", domain="bad")
        assert not ok
        bat = dns_sync.hosts_bat("lan.test", "10.0.0.5")
        assert "lan.test" in bat and "10.0.0.5" in bat

        cfg.public_host = ""
        cfg.save = lambda: True
        mode, msg, path = dns_sync.configure_domain(
            cfg, "lan2.test", "10.0.0.5")
        assert mode == "ag", (mode, msg)
        assert cfg.public_host == "lan2.test"
        assert path == ""

        cfg2 = Config()
        cfg2.adguard_url = ""
        cfg2.public_host = "old.example"
        cfg2.save = lambda: True
        target = str(tmp_path / "hosts.bat")
        mode, msg, path = dns_sync.configure_domain(
            cfg2, "lan3.test", "10.0.0.5", target)
        assert mode == "hosts", (mode, msg)
        assert cfg2.public_host == ""
        assert path == target and os.path.exists(target)
    finally:
        srv.shutdown()

def test_dns_helpers():
    import dns_sync
    assert dns_sync.suggest_domain("My PC").endswith(".lan")
    assert dns_sync.suggest_domain("").endswith(".lan")
    assert dns_sync.guess_gateway_url("192.168.1.50") == "http://192.168.1.1:3000"
    assert dns_sync.guess_gateway_url("bad") == ""



def test_web_i18n_script_literals():
    from i18n import localize_html
    html = '<script>showToast("\u6b63\u5728\u4e0a\u4f20\uff0c\u5b8c\u6210\u540e\u4f1a\u81ea\u52a8\u5237\u65b0");</script>'
    out = localize_html(html, "en")
    assert "Uploading — the page refreshes when done" in out
    assert "\u6b63\u5728Upload" not in out
    zh = localize_html(html, "zh")
    assert zh == html
    dyn = '<script>var s="\u4e0a\u4f20" + n + " \u4e2a\u6587\u4ef6";</script>'
    out2 = localize_html(dyn, "en")
    assert 'var s="Upload" + n + " \u4e2a\u6587\u4ef6";' in out2


def test_thumbnail_cache_stats(tmp_path):
    from PIL import Image
    from thumbnails import ThumbnailCache
    src = tmp_path / "a.png"
    Image.new("RGB", (40, 30), (220, 40, 40)).save(src)
    cache = ThumbnailCache(str(tmp_path / "cache"))
    assert cache.snapshot()["requests"] == 0
    first = cache.get_or_create(str(src))
    second = cache.get_or_create(str(src))
    snap = cache.snapshot()
    assert first and second and first == second
    assert snap["requests"] == 2
    assert snap["hits"] == 1
    assert snap["generated"] == 1
    assert abs(snap["hit_rate"] - 50.0) < 0.01


def test_upload_parallel_default():
    from config import Config
    assert Config().upload_parallel == 3


def test_session_device_name(tmp_path):
    from users import UserDB

    db = UserDB(str(tmp_path / "users.db"))
    db.ensure_admin("admin", "admin123")
    uid = db.list_users()[0]["id"]
    token = db.create_session(uid, 3600, "127.0.0.1", "书房电脑")
    sess = db.verify_session(token)
    assert sess and sess["device"] == "书房电脑"
    rows = [r for r in db.list_sessions() if r["username"] == "admin"]
    assert rows and rows[0]["device"] == "书房电脑"
    assert db.set_session_device(rows[0]["token_hash"], "客厅 iPad")
    assert db.verify_session(token)["device"] == "客厅 iPad"
    db.close()


def test_filename_validation():
    assert not invalid_filename_reason("正常文件.txt")
    for bad in ("a:b.txt", 'a|b.txt', "CON", "a.", "a ", ""):
        assert invalid_filename_reason(bad), bad
    assert not invalid_relative_reason("sub/a.txt")
    assert invalid_relative_reason("../a.txt")
    assert invalid_relative_reason("sub/./a.txt")
    assert invalid_relative_reason("sub/a:b.txt")

def test_file_requests_lifecycle():
    from file_requests import FileRequests
    with tempfile.TemporaryDirectory() as d:
        req = FileRequests(os.path.join(d, "requests.json"))
        info = req.create("/收件箱", "收集", ttl_hours=1, max_mb=8)
        assert info["path"] == "收件箱"
        assert req.get(info["token"])["title"] == "收集"
        req.record(info["token"], 123)
        assert req.list()[0]["uploads"] == 1
        assert req.delete(info["token"])
        assert req.get(info["token"]) is None


def test_nearby_store_lifecycle():
    from nearby_store import NearbyStore
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "nearby.json")
        store = NearbyStore(path)
        peers = [
            {"name": "同事A", "url": "http://10.0.0.5:8765/", "version": "4.20.0"},
            {"name": "本机", "url": "http://10.0.0.9:8765/", "self": True},
        ]
        store.remember(peers)
        rows = store.recent()
        assert len(rows) == 1 and rows[0]["name"] == "同事A"
        assert store.recent(exclude={"http://10.0.0.5:8765/"}) == []
        again = NearbyStore(path)
        assert again.recent()[0]["url"] == "http://10.0.0.5:8765/"
        again.clear()
        assert again.recent() == []


def test_manual_content():
    import manual
    assert len(manual.CHAPTERS) >= 10
    html = manual.render_manual("zh")
    assert "快速开始" in html and "WebDAV 挂载" in html
    assert html.count('id="manualNav"') == 1
    assert "搜索说明书" in html
    assert manual.plain_lines(manual.CHAPTERS[0])


def test_manual_translations():
    import re
    import manual
    cjk = re.compile(r"[\u4e00-\u9fff]")
    for lang in ("en", "vi"):
        html = manual.render_manual(lang)
        assert 'id="manualNav"' in html
        assert not cjk.search(html), lang
        lines = manual.plain_lines(manual.CHAPTERS[0], lang)
        assert lines
        assert not any(cjk.search(t) for _, t in lines), lang

def test_backup_restore_roundtrip():
    import backup
    from users import UserDB

    with tempfile.TemporaryDirectory() as d:
        cfg = os.path.join(d, "server_config.json")
        sh = os.path.join(d, "shares.json")
        db = os.path.join(d, "users.db")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"port": 9999, "language": "en", "share_dir": d}, f)
        with open(sh, "w", encoding="utf-8") as f:
            json.dump({"links": {}}, f)
        users = UserDB(db)
        users.ensure_admin("admin", "secret123")
        users.create_user("bob", "secret123", "viewer")
        users.close()
        data = backup.build_zip(cfg, db, sh)
        zpath = os.path.join(d, "backup.zip")
        with open(zpath, "wb") as f:
            f.write(data)
        # 弄脏当前数据，确认 restore 会覆盖
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"port": 1111}, f)
        with open(sh, "w", encoding="utf-8") as f:
            json.dump({"links": {"old": {}}}, f)
        users = UserDB(db)
        users.create_user("carol", "secret123", "viewer")
        users.close()
        info = backup.restore_zip(zpath, cfg, db, sh)
        with open(cfg, encoding="utf-8") as f:
            assert json.load(f)["port"] == 9999
        with open(sh, encoding="utf-8") as f:
            assert json.load(f) == {"links": {}}
        users = UserDB(db)
        names = {u["username"] for u in users.list_users()}
        users.close()
        assert names == {"admin", "bob"}
        assert sorted(info["restored"]) == ["config", "shares", "users"]
        assert any(p.endswith(".before-restore-" + info["stamp"])
                   for p in info["snapshots"])


def test_backup_restore_rejects_bad_payload():
    import backup
    with tempfile.TemporaryDirectory() as d:
        cfg = os.path.join(d, "server_config.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"port": 8765}, f)
        bad = os.path.join(d, "bad.zip")
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("server_config.json", "{not json")
        try:
            backup.restore_zip(bad, cfg)
            assert False, "invalid json should fail"
        except backup.RestoreError:
            pass
        with open(cfg, encoding="utf-8") as f:
            assert json.load(f)["port"] == 8765

        slip = os.path.join(d, "slip.zip")
        with zipfile.ZipFile(slip, "w") as z:
            z.writestr("../server_config.json", "{}")
        try:
            backup.restore_zip(slip, cfg)
            assert False, "zip slip should fail"
        except backup.RestoreError:
            pass


def test_is_hidden_respects_windows_attribute(tmp_path):
    if os.name != "nt":
        import pytest
        pytest.skip("Windows only")
    import subprocess
    p = tmp_path / "hidden.txt"
    p.write_text("x", encoding="utf-8")
    subprocess.run(["attrib", "+h", str(p)], check=True)
    assert is_hidden(p.name, str(p))
    assert not is_hidden("visible.txt", str(tmp_path / "visible.txt"))

def test_last_admin_and_revoke_sessions(tmp_path):
    from users import UserDB
    db = UserDB(str(tmp_path / "users.db"))
    db.ensure_admin("admin", "admin123")
    db.create_user("viewer1", "pass1234", "viewer")
    users = {u["username"]: u for u in db.list_users()}
    admin_id = users["admin"]["id"]
    viewer_id = users["viewer1"]["id"]
    assert db.is_last_admin(admin_id)
    assert not db.is_last_admin(viewer_id)
    t1 = db.create_session(admin_id, 3600)
    t2 = db.create_session(admin_id, 3600)
    assert db.verify_session(t1) and db.verify_session(t2)
    n = db.revoke_other_sessions(admin_id, __import__("hashlib").sha256(t1.encode()).hexdigest())
    assert n == 1
    assert db.verify_session(t1) and not db.verify_session(t2)
    db.revoke_user_sessions(admin_id)
    assert not db.verify_session(t1)

def test_mount_acl_read_write(tmp_path):
    from mounts import Mount
    m = Mount("dept", str(tmp_path), "rw",
              read_users=["alice", "Alice", "*dummy"],
              write_users=["bob"])
    assert m.can_read("alice", "viewer")
    assert not m.can_read("carol", "viewer")
    assert m.can_read("", "admin")
    assert m.can_write("bob", "editor")
    assert not m.can_write("alice", "editor")
    assert m.can_write("", "admin")
    cfg = m.to_config()
    assert set(cfg["read_users"]) >= {"alice", "*dummy"}
    assert cfg["write_users"] == ["bob"]

    everyone = Mount("", str(tmp_path), "rw")
    assert everyone.can_read("carol", "viewer")
    assert everyone.can_write("carol", "viewer")

def test_gui_auth_grace():
    """PIN/管理员验证在有效期内不重复弹窗。"""
    if sys.platform != "win32" and not os.environ.get("DISPLAY"):
        pytest.skip("GUI test requires a display")
    import time as _t
    from types import SimpleNamespace
    import gui

    app = object.__new__(gui.LanShareApp)
    app.cfg = SimpleNamespace(app_pin_hash="pbkdf2_sha256$1$aa$bb")
    app._auth_until = _t.monotonic() + 30
    assert app._ask_pin_for_entry() is True

    class _DB:
        def count_admins(self):
            return 1

    app.users_db = _DB()
    app._admin_until = _t.monotonic() + 30
    assert app._confirm_admin("退出") is True


def test_app_pin_hash():
    import applock
    stored = applock.set_pin("4821")
    assert stored.startswith("pbkdf2_sha256$")
    assert "4821" not in stored
    assert applock.verify_pin(stored, "4821")
    assert not applock.verify_pin(stored, "4822")
    assert not applock.verify_pin(stored, "")
    assert not applock.verify_pin("bad", "4821")
    assert not applock.verify_pin("pbkdf2_sha256$1000$aaaa$bbbb", "4821")
    with pytest.raises(ValueError):
        applock.set_pin("123")


def test_security_toggles_persist(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "CONFIG_FILE",
                        str(tmp_path / "server_config.json"))
    c = config.Config()
    c.pin_enabled = False
    c.admin_confirm_enabled = False
    c.idle_lock_min = 5
    assert c.save()
    d = config.Config.load()
    assert d.pin_enabled is False
    assert d.admin_confirm_enabled is False
    assert d.idle_lock_min == 5


def test_totp_rfc6238():
    import totp
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp.hotp(secret, 1, digits=8) == "94287082"
    assert totp.totp(secret, at=59, digits=8) == "94287082"
    assert totp.verify(secret, "94287082", at=59, digits=8)


def test_totp_user_store(tmp_path):
    from users import UserDB
    db = UserDB(str(tmp_path / "u.db"))
    db.ensure_admin("admin", "admin123")
    uid = db.verify("admin", "admin123")["id"]
    assert db.totp_state(uid)["enabled"] is False
    db.set_totp(uid, "JBSWY3DPEHPK3PXP", True)
    state = db.totp_state(uid)
    assert state["enabled"] is True
    assert state["secret"] == "JBSWY3DPEHPK3PXP"
    assert db.verify("admin", "admin123")["totp_enabled"] == 1
