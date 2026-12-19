"""LanShare 桌面端 —— 原生 tkinter/ttk 版本。

设计原则：
* 只用标准库控件（ttk），外观跟随 Windows 原生主题，启动和切换都快；
* 关闭 / 最小化收进系统托盘；
* 所有可见文案走 i18n（中文 / English / Tiếng Việt），切语言重建界面；
* 共享位置、成员、审计、分享、日志分页展示；
* 缓存（上传分片 / 缩略图 / 打包 / 图标）放在程序目录，可一键清理。
"""
import datetime
import os
import queue
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from urllib.parse import quote

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from audit import AuditLog
from config import CONFIG_FILE, USER_DB_FILE, Config
import i18n
import applock
import server as srv
import updater
import dns_sync
import discovery
import backup
from nearby_store import NearbyStore
from mdns import resolve as mdns_resolve
from mounts import alias_error, sanitize_alias, set_default_path
from server import create_server, stop_server
from share import ShareManager
from trash import Trash
from users import UserDB

from version import VERSION as APP_VERSION

try:
    import qrcode
    from PIL import Image, ImageDraw
    import pystray
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAS_DND = True
except ImportError:
    HAS_DND = False

try:
    import winreg
except ImportError:
    winreg = None

APP_TITLE = "LanShare · 局域网共享"
FONT_UI = ("Microsoft YaHei UI", 9) if os.name == "nt" else ("PingFang SC", 12)
FONT_TITLE = (FONT_UI[0], 16, "bold")
FONT_SUB = (FONT_UI[0], 9)
FONT_SMALL = (FONT_UI[0], 8)
FONT_ACTION = (FONT_UI[0], 9, "bold")
FONT_MONO = ("Consolas", 9) if os.name == "nt" else ("Menlo", 11)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "LanShare"


class LanShareApp(tk.Tk, *((TkinterDnD.DnDWrapper,) if HAS_DND else ())):
    POLL_MS = 300

    def __init__(self):
        # Windows：独立 AppUserModelID，任务栏用本程序图标而不是 python.exe
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "Chengling.LanShare")
            except Exception:
                pass
        super().__init__()
        self._first_run = not os.path.exists(CONFIG_FILE)
        self.cfg = Config.load()
        i18n.set_lang(self.cfg.language)

        self.title(f"LanShare {APP_VERSION} · 局域网共享")
        _sw = self.winfo_screenwidth()
        _sh = self.winfo_screenheight()
        _w = min(1180, max(900, _sw - 140))
        _h = min(820, max(600, _sh - 150))
        self.geometry(f"{_w}x{_h}")
        try:
            self._logo64 = tk.PhotoImage(file=self._asset("logo64.png"))
            self._logo48 = tk.PhotoImage(file=self._asset("logo48.png"))
            self._play_img = tk.PhotoImage(file=self._asset("play.png"))
            self._stop_img = tk.PhotoImage(file=self._asset("stop.png"))
            self.iconphoto(True, self._logo64)
            try:
                # 先给当前窗口显式设置 .ico（标题栏 16px 更清晰），
                # 再登记为后续 Toplevel 的默认图标。
                self.iconbitmap(self._asset("lanshare.ico"))
                self.iconbitmap(default=self._asset("lanshare.ico"))
            except Exception:
                pass
        except Exception:
            self._logo64 = self._logo48 = self._play_img = self._stop_img = None
        self.minsize(860, 560)
        self.protocol("WM_DELETE_WINDOW", self._hide_to_tray)
        self.bind("<Unmap>", self._on_unmap)

        self.logs_q = queue.Queue(maxsize=20000)
        self.users_db = UserDB(USER_DB_FILE)
        self.shares = ShareManager()
        self.audit = AuditLog(enabled=self.cfg.audit_enabled)
        self.trash = Trash(days=self.cfg.trash_days, max_mb=self.cfg.trash_max_mb)
        self.httpd = None
        self.server_thread = None
        self._exiting = False
        self.local_ip = (self.cfg.lan_ip.strip() if getattr(
            self.cfg, "lan_ip", "") else "") or self._detect_ip()
        self._last_lan_ip = self.local_ip
        self.tray = None
        self._hiding = False
        self._tray_notified = False
        self._qr_win = None
        self._dnd_ready = False

        self._build_style()
        self._build_menu()
        self._build_header()
        self._build_toolbar()
        self._build_body()
        self._build_statusbar()
        self._bind_dnd()
        self._last_activity = time.monotonic()
        self.bind_all("<KeyPress>", self._note_activity, add="+")
        self.bind_all("<ButtonPress>", self._note_activity, add="+")
        self.bind_all("<Control-Shift-KeyPress-L>",
                      lambda _e: self._lock_now(), add="+")
        self.after(30000, self._idle_tick)
        self.after(5000, self._network_tick)

        self._render_logs_loop()
        self._upload_notices = []
        self._upload_notice_lock = threading.Lock()
        self.after(900, self._set_tray_icon)
        self.after(1200, self._poll_upload_notices)
        self.after(1200, self._metrics_loop)
        self.after(3000, self._health_loop)
        self.after(400, self._self_check)
        self.after(600, self._maybe_first_run)
        if not self.users_db.has_users():
            self.after(150, self._bootstrap_admin)
        if not self._unlock_app():
            self._exiting = True
            self.destroy()
            return
        if (getattr(self.cfg, "app_pin_hash", "") or "").strip():
            self._auth_until = time.monotonic() + 180
            self._admin_until = time.monotonic() + 120
        if self.cfg.auto_start:
            self.after(800, self.start_server)

    # ================= 通用 =================
    def T(self, text):
        return i18n.tr(text, self.cfg.language)

    def _dlg_button(self, parent, text, command, primary=False):
        """对话框按钮：显式配色，避免 ttk 主题把文字吞掉。"""
        return tk.Button(
            parent, text=text, command=command,
            bg="#2563EB" if primary else "#E5E7EB",
            fg="white" if primary else "#111827",
            activebackground="#1D4ED8" if primary else "#D1D5DB",
            activeforeground="white" if primary else "#111827",
            relief="flat", bd=0, padx=14, pady=5, cursor="hand2",
            font=(FONT_UI[0], 10))

    @staticmethod
    @staticmethod
    def _asset(name):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            p = os.path.join(base, "assets", name)
            if os.path.exists(p):
                return p
        return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "assets", name)

    @staticmethod
    def _detect_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("8.8.8.8", 80))
                return s.getsockname()[0]
            finally:
                s.close()
        except OSError:
            return "127.0.0.1"

    def _scheme(self):
        return "https" if getattr(self.cfg, "tls_enabled", False) else "http"

    def _lan_url(self):
        return f"{self._scheme()}://{self.local_ip}:{self.cfg.port}/"

    def _alias_url(self):
        if not self.cfg.use_mdns or self.httpd is None:
            return ""
        if not getattr(self.httpd, "_mdns", None):
            return ""
        return (f"{self._scheme()}://{self.cfg.mdns_hostname}.local:"
                f"{self.cfg.port}/")

    def _public_url(self):
        host = (getattr(self.cfg, "public_host", "") or "").strip()
        if not host:
            return ""
        if host.startswith(("http://", "https://")):
            return host.rstrip("/") + "/"
        default = 443 if self._scheme() == "https" else 80
        port = "" if int(self.cfg.port) == default else f":{self.cfg.port}"
        return f"{self._scheme()}://{host}{port}/"

    def _display_url(self):
        return self._public_url() or self._lan_url()

    def _log(self, msg):
        self.logs_q.put(msg)

    def _toast(self, text, ms=1800):
        """右下角浮一个短提示，不打断操作。"""
        try:
            self._toast_win.destroy()
        except Exception:
            pass
        win = tk.Toplevel(self)
        win.overrideredirect(True)
        win.configure(bg="#111827")
        try:
            win.attributes("-topmost", True)
            win.attributes("-alpha", 0.96)
        except Exception:
            pass
        tk.Label(win, text=text, bg="#111827", fg="white",
                 font=(FONT_UI[0], 9), padx=14, pady=8).pack()
        win.update_idletasks()
        w, h = win.winfo_width(), win.winfo_height()
        x = self.winfo_rootx() + self.winfo_width() - w - 24
        y = self.winfo_rooty() + self.winfo_height() - h - 40
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        self._toast_win = win
        self.after(ms, lambda: win.winfo_exists() and win.destroy())

    def _build_style(self):
        style = ttk.Style(self)
        try:
            if "vista" in style.theme_names():
                style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=26, font=FONT_UI)
        style.configure("Treeview.Heading", font=(FONT_UI[0], 9, "bold"))
        style.configure("Mono.TLabel", font=FONT_MONO)
        style.configure("Hint.TLabel", foreground="#6B7280")
        style.configure("Sub.TLabel", foreground="#6B7280", font=FONT_SUB)
        style.configure("Status.TLabel", padding=(8, 3))
        style.configure("Bar.TFrame", relief="flat")
        style.configure("TLabelframe", padding=12)
        style.configure("TLabelframe.Label",
                        font=(FONT_UI[0], 10, "bold"), foreground="#1D4ED8")
        style.configure("TNotebook.Tab", padding=(14, 7),
                        font=(FONT_UI[0], 10))
        style.map("TNotebook.Tab",
                  foreground=[("selected", "#1D4ED8")])
        style.configure("TButton", padding=(10, 4))
        self.option_add("*Font", FONT_UI)
        self.configure(background="#F6F7F9")

    # ================= 菜单 =================
    def _build_menu(self):
        self.menubar = tk.Menu(self)
        self.file_menu = tk.Menu(self.menubar, tearoff=0)
        self.file_menu.add_command(label=self.T("启动服务"),
                                   command=self.start_server)
        self.file_menu.add_command(label=self.T("停止服务"),
                                   command=self.stop_server)
        self.file_menu.add_separator()
        self.file_menu.add_command(label=self.T("打开浏览器"),
                                   command=self._open_browser)
        self.file_menu.add_command(label=self.T("管理后台"),
                                   command=self._open_browser_admin)
        self.file_menu.add_command(label=self.T("复制访问地址"),
                                   command=self._copy_url)
        self.file_menu.add_command(label=self.T("显示二维码"),
                                   command=self._show_qr)
        self.file_menu.add_command(label=self.T("打开共享目录"),
                                   command=self._open_shared)
        self.file_menu.add_separator()
        self.file_menu.add_command(label=self.T("退出"), command=self._quit)
        self.menubar.add_cascade(label=self.T("文件"), menu=self.file_menu)

        self.tools_menu = tk.Menu(self.menubar, tearoff=0)
        self.tools_menu.add_command(label=self.T("成员管理"),
                                    command=lambda: self._select_tab("成员"))
        self.tools_menu.add_command(label=self.T("审计日志"),
                                    command=lambda: self._select_tab("审计"))
        self.tools_menu.add_command(label=self.T("分享链接"),
                                    command=lambda: self._select_tab("分享"))
        self.tools_menu.add_command(label=self.T("服务日志"),
                                    command=lambda: self._select_tab("日志"))
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label=self.T("备份配置…"),
                                    command=self._backup_config)
        self.tools_menu.add_command(label=self.T("从备份还原…"),
                                    command=self._restore_config)
        self.tools_menu.add_command(label=self.T("域名与 DNS…"),
                                    command=self._domain_dialog)
        self.tools_menu.add_command(label=self.T("局域网发现…"),
                                    command=self._discovery_dialog)
        self.tools_menu.add_command(label=self.T("WebDAV 配置…"),
                                    command=self._webdav_dialog)
        self.tools_menu.add_command(label=self.T("网络诊断…"),
                                    command=self._network_diag)
        self.tools_menu.add_command(label=self.T("设置进入 PIN…"),
                                    command=self._set_app_pin)
        self.tools_menu.add_command(label=self.T("清理缓存…"),
                                    command=self._clean_cache_dialog)
        self.tools_menu.add_command(label=self.T("打开缓存目录"),
                                    command=self._open_cache_dir)
        self.menubar.add_cascade(label=self.T("工具"), menu=self.tools_menu)

        self.lang_var = tk.StringVar(value=self.cfg.language)
        self.lang_menu = tk.Menu(self.menubar, tearoff=0)
        for code, name in i18n.LANGS.items():
            self.lang_menu.add_radiobutton(
                label=name, value=code, variable=self.lang_var,
                command=lambda c=code: self._switch_language(c))
        self.menubar.add_cascade(label=self.T("语言"), menu=self.lang_menu)

        self.help_menu = tk.Menu(self.menubar, tearoff=0)
        self.help_menu.add_command(label=self.T("使用说明书…"),
                                   command=self._help_manual)
        self.help_menu.add_separator()
        self.help_menu.add_command(label=self.T("检查更新…"),
                                   command=self._check_update)
        self.help_menu.add_separator()
        self.help_menu.add_command(label=self.T("关于"), command=self._about)
        self.menubar.add_cascade(label=self.T("帮助"), menu=self.help_menu)
        self.config(menu=self.menubar)

    # ================= 工具栏 =================
    def _build_header(self):
        head = tk.Frame(self, bg="#FFFFFF")
        head.pack(side="top", fill="x")
        head.columnconfigure(1, weight=1)
        head.grid_rowconfigure(0, minsize=8)

        inner = tk.Frame(head, bg="#FFFFFF")
        inner.grid(row=1, column=0, columnspan=4, sticky="ew",
                   padx=16, pady=(6, 10))
        inner.columnconfigure(1, weight=1)

        if self._logo48 is not None:
            logo = tk.Label(inner, image=self._logo48, bg="#FFFFFF", bd=0)
        else:
            logo = tk.Label(inner, text="L", bg="#2563EB", fg="white",
                            font=(FONT_UI[0], 18, "bold"), width=2)
        logo.grid(row=0, column=0, rowspan=2, padx=(0, 12))

        tk.Label(inner, text="LanShare", font=FONT_TITLE, bg="#FFFFFF",
                 fg="#111827").grid(row=0, column=1, sticky="sw")
        tk.Label(inner, text=self.T("局域网共享") + "  ·  " + self.T("拖进去就能传"),
                 font=FONT_SUB, bg="#FFFFFF", fg="#6B7280"
                 ).grid(row=1, column=1, sticky="nw")

        self.status_dot = tk.Label(inner, text="●", font=(FONT_UI[0], 11),
                                   bg="#FFFFFF", fg="#DC2626")
        self.status_dot.grid(row=0, column=2, sticky="se", padx=(0, 4))
        self.status_head = tk.Label(inner, text=self.T("已停止"), bg="#FFFFFF",
                                    font=FONT_ACTION, fg="#DC2626")
        self.status_head.grid(row=0, column=3, sticky="sw")
        self.port_head = tk.Label(inner, text=f":{self.cfg.port}",
                                  bg="#FFFFFF", font=FONT_SMALL, fg="#6B7280")
        self.port_head.grid(row=1, column=2, columnspan=2, sticky="ne")

        tk.Frame(head, bg="#E5E7EB", height=1).grid(
            row=2, column=0, columnspan=4, sticky="ew")

    def _build_toolbar(self):
        self.toolbar = ttk.Frame(self, padding=(12, 8, 12, 2))
        self.toolbar.pack(side="top", fill="x")
        self.toolbar.columnconfigure(3, weight=1)

        self.btn_toggle = tk.Button(
            self.toolbar, text=self.T("启动服务"), command=self.toggle_server,
            bg="#2563EB", fg="white", activebackground="#1D4ED8",
            activeforeground="white", relief="flat", bd=0, padx=14, pady=6,
            font=FONT_ACTION, cursor="hand2",
            image=self._play_img, compound="left")
        self.btn_toggle.grid(row=0, column=0, padx=(0, 8))
        ttk.Button(self.toolbar, text=self.T("打开浏览器"),
                   command=self._open_browser).grid(row=0, column=1, padx=(0, 8))

        self.url_var = tk.StringVar(value=self.T("启动后显示访问地址"))
        self.url_entry = ttk.Entry(self.toolbar, textvariable=self.url_var,
                                   state="readonly", font=FONT_MONO)
        self.url_entry.grid(row=0, column=2, columnspan=2, sticky="ew")
        ttk.Button(self.toolbar, text=self.T("复制"), width=6,
                   command=self._copy_url).grid(row=0, column=4, padx=(6, 0))
        ttk.Button(self.toolbar, text=self.T("二维码"), width=8,
                   command=self._show_qr).grid(row=0, column=5, padx=(4, 0))
        ttk.Button(self.toolbar, text="WebDAV", width=9,
                   command=self._webdav_dialog).grid(row=0, column=6, padx=(4, 0))

        # 第二行：别名和 IP 都显示，都能单独复制
        info = ttk.Frame(self, padding=(12, 4, 12, 2))
        info.pack(side="top", fill="x")
        info.columnconfigure(4, weight=1)

        ttk.Label(info, text=self.T("域名/别名："), style="Hint.TLabel").grid(
            row=0, column=0, sticky="w")
        self.alias_var = tk.StringVar(value="—")
        ttk.Label(info, textvariable=self.alias_var, font=FONT_MONO,
                  foreground="#2563EB").grid(row=0, column=1, sticky="w")
        self.btn_copy_alias = ttk.Button(
            info, text=self.T("复制别名"), command=self._copy_alias,
            state="disabled")
        self.btn_copy_alias.grid(row=0, column=2, padx=(6, 16))
        ttk.Separator(info, orient="vertical").grid(
            row=0, column=3, sticky="ns", padx=(0, 14))
        ttk.Label(info, text=self.T("IP："), style="Hint.TLabel").grid(
            row=0, column=4, sticky="e")
        self.ip_var = tk.StringVar(value="—")
        ttk.Label(info, textvariable=self.ip_var, font=FONT_MONO,
                  foreground="#111827").grid(row=0, column=5, sticky="w")
        self.btn_copy_ip = ttk.Button(info, text=self.T("复制 IP"),
                                      command=self._copy_ip, state="disabled")
        self.btn_copy_ip.grid(row=0, column=6, padx=(6, 0))
        ttk.Button(info, text=self.T("附近设备"), command=self._discovery_dialog).grid(
            row=0, column=7, padx=(10, 0))

    # ================= 主体 =================
    def _build_body(self):
        self.body = ttk.Frame(self, padding=(8, 0))
        self.body.pack(side="top", fill="both", expand=True)
        self.body.rowconfigure(0, weight=1)
        self.body.columnconfigure(0, weight=1)

        self.nb = ttk.Notebook(self.body)
        self.nb.grid(row=0, column=0, sticky="nsew")

        self.tab_overview = ttk.Frame(self.nb, padding=8)
        self.tab_settings = ttk.Frame(self.nb, padding=8)
        self.tab_users = ttk.Frame(self.nb, padding=8)
        self.tab_audit = ttk.Frame(self.nb, padding=8)
        self.tab_shares = ttk.Frame(self.nb, padding=8)
        self.tab_logs = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.tab_overview, text=self.T("概览"))
        self.nb.add(self.tab_settings, text=self.T("设置"))
        self.nb.add(self.tab_users, text=self.T("成员"))
        self.nb.add(self.tab_audit, text=self.T("审计"))
        self.nb.add(self.tab_shares, text=self.T("分享"))
        self.nb.add(self.tab_logs, text=self.T("日志"))
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._on_tab_changed())

        self._build_overview()
        self._build_settings()
        self._build_users()
        self._build_audit()
        self._build_shares()
        self._build_logs()

    def _select_tab(self, name):
        mapping = {"概览": self.tab_overview, "设置": self.tab_settings,
                   "成员": self.tab_users,
                   "审计": self.tab_audit, "分享": self.tab_shares,
                   "日志": self.tab_logs}
        tab = mapping.get(name)
        if tab is not None:
            self.nb.select(tab)

    def _on_tab_changed(self):
        cur = self.nb.tab(self.nb.select(), "text")
        if cur == self.T("成员"):
            self._refresh_users()
        elif cur == self.T("审计"):
            self._refresh_audit()
        elif cur == self.T("分享"):
            self._refresh_shares()

    # ---------- 概览：共享位置 + 设置 ----------
    def _build_overview(self):
        left = ttk.LabelFrame(self.tab_overview, text=self.T("共享位置"), padding=6)
        left.pack(fill="both", expand=True)

        cols = ("alias", "mode", "path", "acl")
        self.mount_tree = ttk.Treeview(left, columns=cols, show="headings",
                                       selectmode="browse", height=8)
        for key, label, width in (("alias", self.T("别名"), 110),
                                  ("mode", self.T("模式"), 70),
                                  ("path", self.T("路径"), 380),
                                  ("acl", self.T("访问"), 190)):
            self.mount_tree.heading(key, text=label)
            self.mount_tree.column(key, width=width, anchor="w",
                                   stretch=(key == "path"))
        self.mount_tree.pack(fill="both", expand=True)
        self.mount_tree.bind("<Double-1>", lambda e: self._edit_mount())

        bar = ttk.Frame(left)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in ((self.T("添加"), self._add_mount),
                          (self.T("编辑"), self._edit_mount),
                          (self.T("移除"), self._remove_mount),
                          (self.T("打开"), self._open_mount)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text=self.T("刷新"), command=self._refresh_mounts
                   ).pack(side="right")

        self._refresh_mounts()

    def _build_settings(self):
        self.set_vars = {}
        self.bool_vars = {}

        def field(box, r, c, label, key):
            cell = ttk.Frame(box)
            cell.grid(row=r, column=c, sticky="ew", padx=(0, 12), pady=(0, 8))
            ttk.Label(cell, text=label, style="Sub.TLabel").pack(anchor="w")
            var = tk.StringVar()
            self.set_vars[key] = var
            ttk.Entry(cell, textvariable=var, width=18).pack(fill="x")

        outer = ttk.Frame(self.tab_settings)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0,
                           background=ttk.Style().lookup("TFrame", "background") or "#f4f5f7")
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        inner = ttk.Frame(canvas)
        inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfigure(inner_id, width=e.width))

        wrap = ttk.Frame(inner, padding=4)
        wrap.pack(fill="both", expand=True)
        wrap.columnconfigure(0, weight=1, uniform="set")
        wrap.columnconfigure(1, weight=1, uniform="set")
        wrap.rowconfigure(0, weight=1)
        left = ttk.Frame(wrap)
        right = ttk.Frame(wrap)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        g1 = ttk.LabelFrame(left, text=self.T("网络与上传"), padding=10)
        g1.pack(fill="x", pady=(0, 10))
        g1.columnconfigure(0, weight=1)
        g1.columnconfigure(1, weight=1)
        field(g1, 0, 0, self.T("端口"), "port")
        field(g1, 0, 1, self.T("每 IP 连接数"), "conn")
        field(g1, 1, 0, self.T("单文件上限 MB"), "max_mb")
        field(g1, 1, 1, self.T("白天限速 MB/s"), "rate_day")
        field(g1, 2, 0, self.T("夜间限速 MB/s"), "rate_night")
        field(g1, 2, 1, self.T("夜间时段"), "night")
        field(g1, 3, 0, self.T("上传并发分片"), "parallel")
        ttk.Label(g1, text=self.T("1-6，默认 3"),
                  style="Hint.TLabel").grid(row=3, column=1, sticky="w",
                                            pady=(20, 0))
        field(g1, 5, 0, self.T("备份目录（可填 NAS/UNC）"), "backup_dir")
        field(g1, 5, 1, self.T("备份间隔小时"), "backup_hours")
        field(g1, 6, 0, self.T("保留份数"), "backup_keep")
        field(g1, 4, 0, self.T("本机设备名称"), "device")
        field(g1, 7, 0, self.T("空闲自动锁定（分钟，0=关）"), "idle_lock")
        ttk.Label(g1, text=self.T("无操作到时间自动缩到托盘并锁定"),
                  style="Hint.TLabel").grid(row=7, column=1, sticky="w",
                                            pady=(20, 0))
        ttk.Label(g1, text=self.T("网页端显示这台服务器的名字"),
                  style="Hint.TLabel").grid(row=4, column=1, sticky="w",
                                            pady=(20, 0))

        g3 = ttk.LabelFrame(left, text=self.T("其他"), padding=10)
        g3.pack(fill="x", pady=(0, 10))
        g3.columnconfigure(0, weight=1)
        g3.columnconfigure(1, weight=1)
        others = [("show_hidden", self.T("显示隐藏文件")),
                  ("use_mdns", self.T("mDNS 域名")),
                  ("auto_start", self.T("启动即开服务")),
                  ("autostart", self.T("开机自启"))]
        for i, (key, label) in enumerate(others):
            var = tk.BooleanVar(value=False)
            self.bool_vars[key] = var
            ttk.Checkbutton(g3, text=label, variable=var).grid(
                row=i // 2, column=i % 2, sticky="w", pady=3)

        cache_box = ttk.LabelFrame(left, text=self.T("缓存"), padding=10)
        cache_box.pack(fill="x")
        cache_box.columnconfigure(0, weight=1)
        self.cache_label = ttk.Label(cache_box, text="—", style="Hint.TLabel")
        self.cache_label.grid(row=0, column=0, sticky="w")
        btns = ttk.Frame(cache_box)
        btns.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(btns, text=self.T("清理"), width=8,
                   command=self._clean_cache).pack(side="left")
        ttk.Button(btns, text=self.T("更改位置"),
                   command=self._change_cache_dir).pack(side="left", padx=(6, 0))

        g2 = ttk.LabelFrame(right, text=self.T("功能开关"), padding=10)
        g2.pack(fill="x", pady=(0, 10))
        g2.columnconfigure(0, weight=1)
        g2.columnconfigure(1, weight=1)
        switches = [("readonly", self.T("只读模式")),
                    ("require_login", self.T("需要登录")),
                    ("lan_only", self.T("仅允许局域网访问")),
                    ("device_approval", self.T("设备准入")),
                    ("enable_thumbnails", self.T("图片缩略图")),
                    ("enable_fulltext", self.T("全文搜索")),
                    ("audit_enabled", self.T("审计日志")),
                    ("webdav_enabled", self.T("WebDAV 挂载")),
                    ("tls_enabled", self.T("HTTPS / TLS")),
                    ("pin_enabled", self.T("进入 PIN")),
                    ("admin_confirm_enabled", self.T("退出/托盘需管理员"))]
        for i, (key, label) in enumerate(switches):
            var = tk.BooleanVar(value=False)
            self.bool_vars[key] = var
            ttk.Checkbutton(g2, text=label, variable=var).grid(
                row=i // 2, column=i % 2, sticky="w", pady=4)

        tips = ttk.LabelFrame(right, text=self.T("说明"), padding=10)
        tips.pack(fill="x", pady=(0, 10))
        ttk.Label(tips, text=self.T("修改后点“保存设置”立即生效；端口/HTTPS/mDNS 变更会自动重启服务。"),
                  style="Hint.TLabel", wraplength=420, justify="left").pack(anchor="w")
        ttk.Label(tips, text=self.T("上传并发分片越高越快，网络差时建议 2-3。"),
                  style="Hint.TLabel", wraplength=420, justify="left").pack(anchor="w", pady=(4, 0))

        save_bar = ttk.Frame(right)
        save_bar.pack(fill="x", pady=(4, 0))
        ttk.Button(save_bar, text=self.T("保存设置"),
                   command=self._save_settings).pack(side="right")

        self._load_settings_into_ui()

    def _load_settings_into_ui(self):
        c = self.cfg
        self.set_vars["port"].set(str(c.port))
        self.set_vars["max_mb"].set(str(c.max_upload_mb))
        self.set_vars["parallel"].set(str(getattr(c, "upload_parallel", 3)))
        self.set_vars["idle_lock"].set(str(getattr(c, "idle_lock_min", 10)))
        self.set_vars["device"].set(str(getattr(c, "device_name", "")))
        self.set_vars["backup_dir"].set(str(getattr(c, "backup_dir", "")))
        self.set_vars["backup_hours"].set(str(getattr(c, "backup_interval_hours", 0)))
        self.set_vars["backup_keep"].set(str(getattr(c, "backup_keep", 7)))
        self.set_vars["rate_day"].set(str(c.rate_limit_mbps))
        self.set_vars["rate_night"].set(str(c.rate_night_mbps))
        self.set_vars["conn"].set(str(c.max_connections_per_ip))
        self.set_vars["night"].set(f"{c.rate_night_start}-{c.rate_night_end}")
        for key, var in self.bool_vars.items():
            if key == "autostart":
                var.set(self._autostart_enabled())
            else:
                var.set(bool(getattr(c, key, False)))
        self._update_cache_label()

    def _save_settings(self):
        try:
            port = int(self.set_vars["port"].get() or 0)
            max_mb = int(self.set_vars["max_mb"].get() or 0)
            parallel = int(self.set_vars["parallel"].get() or 3)
            idle_lock = int(self.set_vars["idle_lock"].get() or 0)
            rate_day = int(self.set_vars["rate_day"].get() or 0)
            rate_night = int(self.set_vars["rate_night"].get() or 0)
            conn = int(self.set_vars["conn"].get() or 16)
        except ValueError:
            messagebox.showerror(self.T("参数错误"), self.T("请输入数字"))
            return
        if not 1 <= port <= 65535:
            messagebox.showerror(self.T("参数错误"), self.T("端口范围 1-65535"))
            return
        window = (self.set_vars["night"].get() or "").strip()
        if window:
            from ratelimit import parse_hhmm
            parts = window.replace("—", "-").split("-")
            if len(parts) != 2 or not parse_hhmm(parts[0]) or \
                    not parse_hhmm(parts[1]):
                messagebox.showerror(self.T("参数错误"),
                                     self.T("夜间时段格式应为 23:00-08:00"))
                return
            night_start, night_end = parts[0].strip(), parts[1].strip()
        else:
            night_start, night_end = self.cfg.rate_night_start, \
                self.cfg.rate_night_end

        tls_want = bool(self.bool_vars["tls_enabled"].get())
        if tls_want and not getattr(self.cfg, "tls_enabled", False):
            if not self._prepare_cert():
                self.bool_vars["tls_enabled"].set(False)
                return

        old_port = self.cfg.port
        old_tls = bool(getattr(self.cfg, "tls_enabled", False))
        old_mdns = bool(getattr(self.cfg, "use_mdns", True))
        old_host = self.cfg.mdns_hostname
        old_backup = (getattr(self.cfg, "backup_dir", ""),
                      getattr(self.cfg, "backup_interval_hours", 0))
        old_webdav = bool(getattr(self.cfg, "webdav_enabled", True))

        self.cfg.port = port
        self.cfg.max_upload_mb = max(0, max_mb)
        self.cfg.upload_parallel = max(1, min(6, parallel))
        self.cfg.idle_lock_min = max(0, min(1440, idle_lock))
        self.cfg.device_name = (self.set_vars["device"].get() or "").strip()[:32]
        self.cfg.backup_dir = (self.set_vars["backup_dir"].get() or "").strip()
        try:
            self.cfg.backup_interval_hours = max(0, int(self.set_vars["backup_hours"].get() or 0))
            self.cfg.backup_keep = max(1, int(self.set_vars["backup_keep"].get() or 7))
        except ValueError:
            messagebox.showerror(self.T("参数错误"), self.T("备份间隔/保留份数必须是数字"))
            return
        self.cfg.rate_limit_mbps = max(0, rate_day)
        self.cfg.rate_night_mbps = max(0, rate_night)
        self.cfg.rate_night_start = night_start
        self.cfg.rate_night_end = night_end
        self.cfg.max_connections_per_ip = max(1, conn)
        for key in ("readonly", "show_hidden", "enable_thumbnails",
                    "enable_fulltext", "use_mdns", "audit_enabled",
                    "auto_start", "require_login", "tls_enabled",
                    "webdav_enabled", "lan_only", "device_approval",
                    "pin_enabled", "admin_confirm_enabled"):
            setattr(self.cfg, key, bool(self.bool_vars[key].get()))
        autostart = bool(self.bool_vars["autostart"].get())
        if autostart != self._autostart_enabled():
            self._set_autostart(autostart)
        self.audit.enabled = self.cfg.audit_enabled
        self.cfg.save()

        # 能在运行时改的立刻生效（cfg/handler 共享同一个对象）
        handler = None
        if self.httpd:
            handler = getattr(self.httpd.RequestHandlerClass, "func", None)
        if handler is not None:
            try:
                handler.conn_limiter.max_per_ip = max(
                    1, self.cfg.max_connections_per_ip)
            except Exception:
                pass
            try:
                from ratelimit import effective_rate_mbps
                mbps = effective_rate_mbps(self.cfg)
                handler.rate_limiter.set_rate(mbps * 1024 * 1024 // 8)
            except Exception:
                pass

        needs_restart = (self.httpd is not None and (
            port != old_port or tls_want != old_tls or
            bool(self.cfg.use_mdns) != old_mdns or
            self.cfg.mdns_hostname != old_host or
            bool(getattr(self.cfg, "webdav_enabled", True)) != old_webdav or
            (getattr(self.cfg, "backup_dir", ""),
             getattr(self.cfg, "backup_interval_hours", 0)) != old_backup))
        self._update_url()
        if needs_restart:
            self._log(f"[系统] {self.T('设置已保存，正在重启服务…')}")
            self.stop_server(force=True)
            self.after(400, self.start_server)
        else:
            self._log(f"[系统] {self.T('设置已保存，立即生效')}")
            try:
                self.status_ip.configure(text=self.T("设置已保存"))
                self.after(1200, self._update_status)
            except Exception:
                pass

    def _prepare_cert(self):
        import tls as tls_mod
        cert_dir = os.path.join(os.path.dirname(os.path.abspath(CONFIG_FILE)),
                                "certs")
        cert = getattr(self.cfg, "tls_cert", "") or os.path.join(
            cert_dir, "server.crt")
        key = getattr(self.cfg, "tls_key", "") or os.path.join(
            cert_dir, "server.key")
        try:
            tls_mod.ensure_cert(cert, key, self.local_ip or "lanshare")
        except Exception as e:
            messagebox.showerror(self.T("HTTPS 需要证书"), str(e))
            return False
        self.cfg.tls_cert, self.cfg.tls_key = cert, key
        return True

    # ---------- 共享位置 ----------
    def _refresh_mounts(self):
        self.mount_tree.delete(*self.mount_tree.get_children())
        mounts = list(self.cfg.mounts or [])
        if not mounts:
            mounts = [{"alias": "", "path": self.cfg.share_dir, "mode": "rw"}]
            self.cfg.mounts = mounts
        self._mounts = mounts
        for i, m in enumerate(mounts):
            mode = {"rw": self.T("读写"), "ro": self.T("只读"),
                    "drop": self.T("投递箱")}.get(m.get("mode", "rw"),
                                                   self.T("读写"))
            alias = m.get("alias") or self.T("(默认)")
            readers = ", ".join(m.get("read_users") or []) or self.T("全部")
            writers = ", ".join(m.get("write_users") or []) or self.T("全部")
            acl = f"{self.T('读')}:{readers} / {self.T('写')}:{writers}"
            self.mount_tree.insert("", "end", iid=str(i),
                                   values=(alias, mode, m.get("path", ""), acl))

    def _selected_mount(self):
        sel = self.mount_tree.selection()
        return int(sel[0]) if sel else None

    def _add_mount(self):
        d = filedialog.askdirectory(title=self.T("添加共享目录"))
        if not d:
            return
        mounts = [dict(m) for m in (self.cfg.mounts or [])]
        base = os.path.basename(d.rstrip("/\\")) or "share"
        alias = sanitize_alias(base)
        if any(m.get("alias", "").lower() == alias.lower() and alias
               for m in mounts):
            n = 2
            while any(m.get("alias", "").lower() == f"{alias}{n}".lower()
                      for m in mounts):
                n += 1
            alias = f"{alias}{n}"
        mounts.append({"alias": alias, "path": d, "mode": "rw"})
        self.cfg.mounts = mounts
        self.cfg.save()
        self._refresh_mounts()
        self._log(f"[系统] {self.T('已添加共享位置')} {alias} → {d}")
        self._restart_if_running()

    def _edit_mount(self):
        idx = self._selected_mount()
        if idx is None:
            return
        m = self.cfg.mounts[idx]
        win = tk.Toplevel(self)
        win.title(self.T("编辑共享位置"))
        win.transient(self)
        win.resizable(False, False)
        win.geometry("560x520")

        ttk.Label(win, text=self.T("别名")).grid(row=0, column=0, sticky="w",
                                                padx=12, pady=(14, 4))
        alias_var = tk.StringVar(value=m.get("alias", ""))
        alias_entry = ttk.Entry(win, textvariable=alias_var, width=34)
        alias_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12),
                         pady=(14, 4))
        ttk.Label(win, text=self.T("路径")).grid(row=1, column=0, sticky="w",
                                                padx=12, pady=4)
        path_var = tk.StringVar(value=m.get("path", ""))
        ttk.Entry(win, textvariable=path_var, width=34).grid(
            row=1, column=1, sticky="ew", padx=(0, 12), pady=4)
        ttk.Button(win, text=self.T("浏览…"),
                   command=lambda: self._pick_into(path_var)).grid(
            row=1, column=2, padx=(0, 12), pady=4)
        ttk.Label(win, text=self.T("模式")).grid(row=2, column=0, sticky="w",
                                                padx=12, pady=4)
        mode_var = tk.StringVar(value=m.get("mode", "rw"))
        mode_box = ttk.Combobox(win, state="readonly", width=12,
                                values=["rw", "ro", "drop"])
        mode_box.set(mode_var.get())
        mode_box.grid(row=2, column=1, sticky="w", padx=(0, 12), pady=4)
        try:
            all_users = [u.get("username", "") for u in self.users_db.list_users()]
        except Exception:
            all_users = []
        names = sorted({x for x in all_users if x} |
                       set(m.get("read_users") or []) |
                       set(m.get("write_users") or []))
        user_box = {}

        def picker(row, label, key):
            ttk.Label(win, text=self.T(label)).grid(
                row=row, column=0, sticky="nw", padx=12, pady=(6, 4))
            wrap = ttk.Frame(win)
            wrap.grid(row=row, column=1, columnspan=2, sticky="ew",
                      padx=(0, 12), pady=(6, 4))
            bg = ttk.Style().lookup("TFrame", "background") or "#f0f0f0"
            canvas = tk.Canvas(wrap, height=74, highlightthickness=0,
                               background=bg)
            sb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=sb.set)
            canvas.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            inner = ttk.Frame(canvas)
            inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")
            inner.bind("<Configure>",
                       lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.bind("<Configure>",
                        lambda e: canvas.itemconfigure(inner_id, width=e.width))

            def wheel(e):
                canvas.yview_scroll(int(-e.delta / 120), "units")
            canvas.bind("<Enter>",
                        lambda e: canvas.bind_all("<MouseWheel>", wheel))
            canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

            selected = set(m.get(key) or [])
            vars_map = {}
            if not names:
                ttk.Label(inner, text=self.T("暂无用户"),
                          style="Sub.TLabel").grid(
                    row=0, column=0, sticky="w", padx=8, pady=6)
            for i, name in enumerate(names):
                var = tk.BooleanVar(value=name in selected)
                ttk.Checkbutton(inner, text=name, variable=var).grid(
                    row=i // 2, column=i % 2, sticky="w",
                    padx=(8, 18), pady=1)
                vars_map[name] = var
            user_box[key] = vars_map

        picker(3, "可读用户", "read_users")
        picker(4, "可写用户", "write_users")
        ttk.Label(win, text=self.T("未勾选 = 所有人（可多选）"),
                  style="Sub.TLabel").grid(row=5, column=0, columnspan=3,
                                           sticky="w", padx=12)
        win.columnconfigure(1, weight=1)

        def submit():
            alias = alias_var.get().strip()
            path = path_var.get().strip()
            mode = mode_box.get() or "rw"
            if not path or not os.path.isdir(path):
                messagebox.showerror(self.T("目录不存在"), path or "-",
                                     parent=win)
                return
            err = alias_error(alias)
            if err:
                messagebox.showerror(self.T("别名不合法"), err, parent=win)
                return
            others = [x for i, x in enumerate(self.cfg.mounts) if i != idx]
            if alias and any((x.get("alias") or "").lower() == alias.lower()
                             for x in others):
                messagebox.showerror(self.T("别名重复"), alias, parent=win)
                return
            if not alias and any(not (x.get("alias") or "").strip()
                                 for x in others):
                messagebox.showerror(
                    self.T("已有默认共享位置，请给这个位置起一个别名"),
                    self.T("只有第一个共享位置可以留空别名；其他位置必须填写唯一的别名"),
                    parent=win)
                return
            mounts = [dict(x) for x in self.cfg.mounts]
            row = {"alias": alias, "path": path, "mode": mode}
            reads = [name for name, var in user_box["read_users"].items()
                     if var.get()]
            writes = [name for name, var in user_box["write_users"].items()
                      if var.get()]
            if reads:
                row["read_users"] = reads
            if writes:
                row["write_users"] = writes
            mounts[idx] = row
            self.cfg.mounts = mounts
            if not alias:
                self.cfg.share_dir = path
            self.cfg.save()
            self._refresh_mounts()
            self._log(f"[系统] {self.T('共享位置已更新')} {alias or self.T('(默认)')}")
            win.destroy()
            self._restart_if_running()

        btns = ttk.Frame(win)
        btns.grid(row=6, column=0, columnspan=3, sticky="e", padx=12, pady=10)
        ttk.Button(btns, text=self.T("取消"), command=win.destroy).pack(
            side="right", padx=(6, 0))
        ttk.Button(btns, text=self.T("保存"), command=submit).pack(side="right")

    def _pick_into(self, var):
        d = filedialog.askdirectory(title=self.T("选择文件夹"))
        if d:
            var.set(d)

    def _remove_mount(self):
        idx = self._selected_mount()
        if idx is None:
            return
        if len(self.cfg.mounts) <= 1:
            messagebox.showinfo(self.T("提示"), self.T("至少要保留一个共享位置"))
            return
        name = self.cfg.mounts[idx].get("alias") or self.T("(默认)")
        if not messagebox.askyesno(self.T("移除共享位置"),
                                   f"{name}?"):
            return
        mounts = [dict(m) for m in self.cfg.mounts]
        mounts.pop(idx)
        self.cfg.mounts = mounts
        if mounts and not mounts[0].get("alias"):
            self.cfg.share_dir = mounts[0]["path"]
        self.cfg.save()
        self._refresh_mounts()
        self._restart_if_running()

    def _open_mount(self):
        idx = self._selected_mount()
        if idx is None:
            return
        self._open_path(self.cfg.mounts[idx].get("path", ""))

    def _open_path(self, path):
        if not path or not os.path.isdir(path):
            messagebox.showerror(self.T("目录不存在"), path or "-")
            return
        try:
            if os.name == "nt":
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            messagebox.showerror(self.T("打开失败"), str(e))

    def _open_shared(self):
        self._open_path(self.cfg.share_dir)

    def _restart_if_running(self):
        if not self.httpd:
            return
        self._log(f"[系统] {self.T('共享位置已变更，重启服务生效')}")
        self.stop_server(force=True)
        self.after(400, self.start_server)

    # ---------- 缓存 ----------
    def _update_cache_label(self):
        try:
            st = srv.cache_stats()
        except Exception:
            self.cache_label.configure(text="—")
            return
        from utils import format_size
        self.cache_label.configure(
            text=f"{st['root']} · {format_size(st['bytes'])} · {st['files']}")

    def _clean_cache(self, older_than=0):
        try:
            from utils import format_size
            freed = srv.clean_cache(older_than=older_than)
            self._log(f"[系统] {self.T('缓存已清理')} · {format_size(freed)}")
            self._update_cache_label()
            return freed
        except Exception as e:
            messagebox.showerror(self.T("清理缓存失败"), str(e))
            return 0

    def _clean_cache_dialog(self):
        st = srv.cache_stats()
        from utils import format_size
        msg = (f"{self.T('缓存目录')}: {st['root']}\n\n"
               f"{self.T('上传分片')}: {format_size(st['uploads'])}\n"
               f"{self.T('缩略图')}: {format_size(st['thumbs'])}\n"
               f"{self.T('打包缓存')}: {format_size(st['zips'])}\n"
               f"{self.T('图标缓存')}: {format_size(st['icons'])}")
        if messagebox.askyesno(self.T("清理缓存"),
                               msg + "\n\n" + self.T("确定全部清除吗？")):
            self._clean_cache()

    def _backup_config(self):
        """把配置/账号/分享/审计打包成一个 zip，方便迁移或回滚。"""
        import sqlite3
        import tempfile
        import zipfile

        target = filedialog.asksaveasfilename(
            title=self.T("备份配置"),
            defaultextension=".zip",
            initialfile="LanShare-backup.zip",
            filetypes=[("Zip", "*.zip")])
        if not target:
            return
        tmp_db = ""
        try:
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
                if os.path.isfile(CONFIG_FILE):
                    z.write(CONFIG_FILE, "server_config.json")
                if os.path.isfile(getattr(self.shares, "path", "")):
                    z.write(self.shares.path, "shares.json")
                ap = getattr(self.audit, "path", "")
                if ap and os.path.isfile(ap):
                    z.write(ap, "audit.jsonl")
                if os.path.isfile(self.users_db.path):
                    fd, tmp_db = tempfile.mkstemp(suffix=".db")
                    os.close(fd)
                    src = sqlite3.connect(
                        f"file:{self.users_db.path}?mode=ro", uri=True)
                    dst = sqlite3.connect(tmp_db)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                        src.close()
                    z.write(tmp_db, "users.db")
        except OSError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        finally:
            if tmp_db:
                try:
                    os.remove(tmp_db)
                except OSError:
                    pass
        self._toast(self.T("备份完成"))
        self._log(f"[系统] {self.T('备份完成')} → {target}")

    def _restore_config(self):
        """从备份 zip 还原配置/账号/分享；还原前停止服务并关闭数据库。"""
        target = filedialog.askopenfilename(
            title=self.T("从备份还原"),
            filetypes=[("LanShare 备份", "*.zip"), ("Zip", "*.zip")])
        if not target:
            return
        if not messagebox.askyesno(
                self.T("从备份还原"),
                self.T("将用备份覆盖当前配置、账号和分享链接，现有文件会留存副本。") +
                "\n\n" + self.T("还原完成后程序会自动重启，确定继续吗？")):
            return
        if self.httpd:
            self.stop_server(force=True)
        try:
            self.users_db.close()
            info = backup.restore_zip(
                target, config_file=CONFIG_FILE,
                users_db=self.users_db.path,
                shares_file=getattr(self.shares, "path", ""),
                audit_file=getattr(self.audit, "path", ""))
        except Exception as e:
            messagebox.showerror(self.T("还原失败"), str(e))
            try:
                self.users_db = UserDB(self.users_db.path)
            except Exception:
                pass
            return
        self._log(f"[系统] {self.T('还原完成')} ← {target} ({', '.join(info['restored'])})")
        messagebox.showinfo(
            self.T("还原完成"),
            self.T("已还原：") + "、".join(info["restored"]) +
            "\n" + self.T("程序即将重新启动。"))
        if not self._relaunch_app():
            try:
                self.users_db = UserDB(self.users_db.path)
            except Exception:
                pass

    def _relaunch_app(self):
        """重启自身；成功返回 True，失败提示并返回 False。"""
        args = [sys.executable]
        if not getattr(sys, "frozen", False):
            args.append(os.path.abspath(sys.argv[0]))
        args.extend(sys.argv[1:])
        try:
            subprocess.Popen(args, cwd=os.getcwd(), close_fds=True)
        except OSError as e:
            messagebox.showerror(self.T("重启失败"), str(e))
            return False
        self.destroy()
        return True

    def _open_cache_dir(self):
        self._open_path(srv.TMP_ROOT)

    def _change_cache_dir(self):
        d = filedialog.askdirectory(title=self.T("选择缓存目录"))
        if not d:
            return
        self.cfg.temp_dir = d
        self.cfg.save()
        srv.configure_temp(self.cfg)
        self._update_cache_label()
        self._log(f"[系统] {self.T('缓存目录已更改')} → {d}")
        if self.httpd:
            self._log(f"[提示] {self.T('重启服务后生效')}")

    # ---------- 成员 ----------
    def _build_users(self):
        cols = ("id", "name", "role", "quota", "created")
        self.user_tree = ttk.Treeview(self.tab_users, columns=cols,
                                      show="headings", selectmode="browse")
        for key, label, width in (("id", "ID", 50),
                                  ("name", self.T("用户名"), 200),
                                  ("role", self.T("角色"), 120),
                                  ("quota", self.T("配额"), 150),
                                  ("created", self.T("创建时间"), 165)):
            self.user_tree.heading(key, text=label)
            self.user_tree.column(key, width=width, anchor="w")
        self.user_tree.pack(fill="both", expand=True)

        bar = ttk.Frame(self.tab_users)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in ((self.T("添加用户"), self._add_user),
                          (self.T("修改角色"), self._change_role),
                          (self.T("改名"), self._rename_user),
                          (self.T("重置密码"), self._reset_password),
                          (self.T("设置配额"), self._set_quota),
                          (self.T("删除"), self._delete_user)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left",
                                                         padx=(0, 4))
        ttk.Button(bar, text=self.T("刷新"), command=self._refresh_users
                   ).pack(side="right")

    def _refresh_users(self):
        if not hasattr(self, "user_tree"):
            return
        self.user_tree.delete(*self.user_tree.get_children())
        try:
            users = self.users_db.list_users()
        except Exception:
            users = []
        for u in users:
            q = int(u.get("quota_mb") or 0)
            used = int(u.get("used") or 0)
            if q:
                quota = "%s / %s MB" % (_mb(used), q)
            else:
                quota = "%s / %s" % (_mb(used), self.T("不限"))
            self.user_tree.insert(
                "", "end", iid=str(u["id"]),
                values=(u["id"], u["username"], self._role_text(u["role"]),
                        quota, u["created_at"]))

    def _selected_user(self):
        sel = self.user_tree.selection()
        return int(sel[0]) if sel else None

    ROLE_LABELS = ("viewer", "editor", "admin")

    def _role_text(self, role):
        return {"viewer": self.T("只读"), "editor": self.T("可读写"),
                "admin": self.T("管理员")}.get(role, role)

    def _ask_role(self, initial="viewer"):
        win = tk.Toplevel(self)
        win.title(self.T("选择角色"))
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        ttk.Label(win, text=self.T("选择这个账号的角色：")).pack(
            padx=18, pady=(16, 8))
        labels = {c: "%s (%s)" % (self._role_text(c), c)
                  for c in self.ROLE_LABELS}
        inv = {v: k for k, v in labels.items()}
        var = tk.StringVar(value=labels.get(initial, labels["viewer"]))
        cb = ttk.Combobox(win, values=list(labels.values()), state="readonly",
                          textvariable=var, width=22)
        cb.pack(padx=18)
        out = {"role": None}

        def ok(event=None):
            out["role"] = inv.get(var.get(), "viewer")
            win.destroy()
        bf = ttk.Frame(win)
        bf.pack(pady=14)
        ttk.Button(bf, text=self.T("确定"), command=ok).pack(side="left", padx=4)
        ttk.Button(bf, text=self.T("取消"), command=lambda: win.destroy()).pack(
            side="left", padx=4)
        win.bind("<Return>", ok)
        win.wait_window()
        return out["role"]

    def _add_user(self):
        name = simpledialog.askstring(self.T("添加用户"), self.T("用户名"),
                                      parent=self)
        if not name:
            return
        pwd = simpledialog.askstring(self.T("添加用户"), self.T("密码（至少 6 位）"),
                                     show="*", parent=self)
        if not pwd:
            return
        role = self._ask_role("viewer") or "viewer"
        try:
            self.users_db.create_user(name.strip(), pwd, role)
        except ValueError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log(f"[系统] {self.T('添加用户')} {name}")
        self._refresh_users()

    def _set_quota(self):
        uid = self._selected_user()
        if uid is None:
            return
        cur = 0
        try:
            cur = int(self.users_db.quota_info(uid).get("quota_mb") or 0)
        except Exception:
            pass
        val = simpledialog.askstring(
            self.T("设置配额"), self.T("配额（MB，0 = 不限）"),
            initialvalue=str(cur), parent=self)
        if val is None:
            return
        try:
            mb = max(0, int(float(val.strip())))
        except ValueError:
            messagebox.showerror(self.T("失败"), self.T("请输入数字"))
            return
        try:
            self.users_db.set_quota(uid, mb)
        except Exception as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log("[系统] %s #%s = %s MB" % (self.T("设置配额"), uid, mb))
        self._refresh_users()

    def _change_role(self):
        uid = self._selected_user()
        if uid is None:
            return
        cur = "viewer"
        try:
            cur = next((u["role"] for u in self.users_db.list_users()
                        if int(u["id"]) == uid), "viewer")
        except Exception:
            pass
        role = self._ask_role(cur)
        if role not in self.ROLE_LABELS:
            return
        try:
            self.users_db.update_role(uid, role)
            self.users_db.revoke_user_sessions(uid)
        except ValueError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log(f"[系统] {self.T('角色已修改')} → {role}")
        self._refresh_users()

    def _rename_user(self):
        uid = self._selected_user()
        if uid is None:
            return
        cur = self.user_tree.item(str(uid), "values")[1]
        new = simpledialog.askstring(self.T("改名"), self.T("新的用户名"),
                                     initialvalue=cur, parent=self)
        if not new or new == cur:
            return
        try:
            self.users_db.rename_user(uid, new.strip())
        except ValueError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log(f"[系统] {cur} → {new}")
        self._refresh_users()

    def _reset_password(self):
        uid = self._selected_user()
        if uid is None:
            return
        pwd = simpledialog.askstring(self.T("重置密码"),
                                     self.T("新密码（至少 6 位）"),
                                     show="*", parent=self)
        if not pwd:
            return
        if len(pwd) < 6:
            messagebox.showerror(self.T("失败"), self.T("密码至少 6 位"))
            return
        try:
            self.users_db.change_password(uid, pwd)
            self.users_db.revoke_user_sessions(uid)
        except ValueError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log(f"[系统] {self.T('密码已重置')}")

    def _delete_user(self):
        uid = self._selected_user()
        if uid is None:
            return
        name = self.user_tree.item(str(uid), "values")[1]
        if not messagebox.askyesno(self.T("删除"), f"{name}?"):
            return
        try:
            self.users_db.delete_user(uid)
        except ValueError as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._log(f"[系统] {self.T('删除用户')} {name}")
        self._refresh_users()

    # ---------- 审计 ----------
    def _build_audit(self):
        self.tab_audit.rowconfigure(0, weight=1)
        self.tab_audit.columnconfigure(0, weight=1)
        wrap = ttk.Frame(self.tab_audit)
        wrap.grid(row=0, column=0, sticky="nsew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        self.audit_text = tk.Text(wrap, wrap="none", font=FONT_MONO,
                                  relief="solid", borderwidth=1)
        ysb = ttk.Scrollbar(wrap, orient="vertical",
                            command=self.audit_text.yview)
        xsb = ttk.Scrollbar(wrap, orient="horizontal",
                            command=self.audit_text.xview)
        self.audit_text.configure(yscrollcommand=ysb.set,
                                  xscrollcommand=xsb.set)
        self.audit_text.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        self.audit_text.configure(state="disabled")

        bar = ttk.Frame(self.tab_audit)
        bar.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(bar, text=self.T("刷新"), command=self._refresh_audit
                   ).pack(side="left")
        ttk.Button(bar, text=self.T("上一页"),
                   command=lambda: self._audit_page(-1)).pack(side="left", padx=(6, 0))
        self.audit_page_label = ttk.Label(bar, text="", style="Hint.TLabel")
        self.audit_page_label.pack(side="left", padx=(6, 0))
        ttk.Button(bar, text=self.T("下一页"),
                   command=lambda: self._audit_page(1)).pack(side="left")
        ttk.Button(bar, text=self.T("打开审计日志"),
                   command=self._open_browser_admin).pack(side="left",
                                                          padx=(6, 0))
        self.audit_page = 0
        self.audit_page_size = 200
        self.audit_lines = []

    def _open_browser_admin(self):
        base = self._lan_url() if self.httpd else self._display_url()
        if not base:
            messagebox.showinfo(self.T("提示"), self.T("请先启动服务"))
            return
        try:
            from server import issue_local_ticket
            token = issue_local_ticket()
            port = self.httpd.server_address[1]
            webbrowser.open(
                f"{self._scheme()}://127.0.0.1:{port}/__local__/{token}"
                "?next=/admin")
            return
        except Exception:
            pass
        webbrowser.open(base.rstrip("/") + "/admin")

    def _refresh_audit(self):
        text = getattr(self, "audit_text", None)
        if text is None:
            return
        path = getattr(self.audit, "path", "audit.jsonl")
        lines = []
        if os.path.exists(path):
            try:
                # 只读最近 5000 条，避免日志无限增长时卡死界面
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    all_lines = f.readlines()
                lines = all_lines[-5000:]
            except OSError:
                lines = []
        entries = []
        for line in lines:
            try:
                entries.append(__import__("json").loads(line))
            except Exception:
                continue
        entries.reverse()  # 最新在上
        self.audit_lines = entries
        size = self.audit_page_size
        pages = max(1, (len(entries) + size - 1) // size)
        self.audit_page = max(0, min(self.audit_page, pages - 1))
        start = self.audit_page * size
        page_items = entries[start:start + size]
        text.configure(state="normal")
        text.delete("1.0", "end")
        for e in page_items:
            flag = "" if e.get("result", "ok") == "ok" else f"  [{e['result']}]"
            text.insert("end", f"[{e.get('time','')}] {e.get('user','-')}  "
                               f"{e.get('action','')}  {e.get('target','')}"
                               f"{flag}\n")
        text.configure(state="disabled")
        if hasattr(self, "audit_page_label"):
            total = len(entries)
            self.audit_page_label.configure(
                text=f"{self.audit_page + 1}/{pages} 页 · 共 {total} 条")

    def _audit_page(self, delta):
        if not getattr(self, "audit_lines", None):
            self._refresh_audit()
            return
        self.audit_page = max(0, self.audit_page + delta)
        self._refresh_audit()

    # ---------- 分享 ----------
    def _share_url(self, token):
        return (self._display_url().rstrip("/") + "/__share__/" +
                quote(str(token), safe="") + "/")

    def _build_shares(self):
        cols = ("path", "expires", "downloads", "accesses", "owner")
        self.share_tree = ttk.Treeview(self.tab_shares, columns=cols,
                                       show="headings", selectmode="browse")
        for key, label, width in (("path", self.T("路径"), 300),
                                  ("expires", self.T("过期"), 150),
                                  ("downloads", self.T("下载"), 90),
                                  ("accesses", self.T("访问"), 80),
                                  ("owner", self.T("创建者"), 110)):
            self.share_tree.heading(key, text=label)
            self.share_tree.column(key, width=width, anchor="w",
                                   stretch=(key == "path"))
        self.share_tree.pack(fill="both", expand=True)
        self.share_tree.bind("<<TreeviewSelect>>", self._share_selected)
        self.share_tree.bind("<Double-1>", lambda e: self._open_share())

        url_bar = ttk.Frame(self.tab_shares)
        url_bar.pack(fill="x", pady=(8, 0))
        ttk.Label(url_bar, text=self.T("链接"),
                  style="Sub.TLabel").pack(side="left")
        self.share_url_var = tk.StringVar(value="")
        self.share_url_entry = ttk.Entry(url_bar, textvariable=self.share_url_var,
                                         state="readonly")
        self.share_url_entry.pack(side="left", fill="x", expand=True,
                                  padx=(6, 6))
        ttk.Button(url_bar, text=self.T("复制链接"), width=9,
                   command=self._copy_share).pack(side="left")

        bar = ttk.Frame(self.tab_shares)
        bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text=self.T("打开分享"), command=self._open_share
                   ).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text=self.T("海报"), command=self._poster_share
                   ).pack(side="left")
        ttk.Button(bar, text=self.T("全部改密码"),
                   command=self._bulk_share_password).pack(side="left",
                                                           padx=(6, 0))
        ttk.Button(bar, text=self.T("删除"), command=self._delete_share
                   ).pack(side="left", padx=(4, 0))
        ttk.Button(bar, text=self.T("刷新"), command=self._refresh_shares
                   ).pack(side="right")

    def _share_selected(self, _event=None):
        sel = self.share_tree.selection() if hasattr(self, "share_tree") else ()
        self.share_url_var.set(self._share_url(sel[0]) if sel else "")

    def _refresh_shares(self):
        if not hasattr(self, "share_tree"):
            return
        self.share_tree.delete(*self.share_tree.get_children())
        try:
            items = self.shares.list()
        except Exception:
            items = []
        for s in items:
            if s.get("expires"):
                exp = datetime.datetime.fromtimestamp(s["expires"]).strftime(
                    "%Y-%m-%d %H:%M")
            else:
                exp = self.T("永久")
            dl = (f"{s.get('downloads', 0)}/{s['max_downloads']}"
                  if s.get("max_downloads") else str(s.get("downloads", 0)))
            if s.get("once"):
                dl += " " + self.T("（一次性）")
            if s.get("has_password"):
                dl += " " + self.T("（有密码）")
            self.share_tree.insert("", "end", iid=s["token"],
                                   values=(s["path"], exp, dl,
                                           str(s.get("accesses", 0) or 0),
                                           s.get("owner", "-") or "-"))
        self.share_url_var.set("")

    def _copy_share(self):
        sel = self.share_tree.selection()
        if not sel:
            messagebox.showinfo(self.T("提示"), self.T("请选择一条分享"))
            return
        url = self._share_url(sel[0])
        self.clipboard_clear()
        self.clipboard_append(url)
        self._toast(self.T("已复制分享链接"))

    def _open_share(self):
        sel = self.share_tree.selection()
        if not sel:
            return
        if not self.httpd:
            messagebox.showinfo(self.T("提示"), self.T("请先启动服务"))
            return
        webbrowser.open(self._share_url(sel[0]))

    def _poster_share(self):
        sel = self.share_tree.selection()
        if not sel:
            return
        if not self.httpd:
            messagebox.showinfo(self.T("提示"), self.T("请先启动服务"))
            return
        webbrowser.open(self._share_url(sel[0]) + "poster.png")

    def _bulk_share_password(self):
        try:
            items = self.shares.list()
        except Exception:
            items = []
        if not items:
            messagebox.showinfo(self.T("提示"), self.T("没有可修改的分享链接"))
            return
        pwd = simpledialog.askstring(
            self.T("批量改密码"), self.T("新密码（留空=取消密码）"),
            parent=self, show="*")
        if pwd is None:
            return
        pwd = pwd.strip()
        if pwd and len(pwd) < 2:
            messagebox.showwarning(self.T("提示"), self.T("密码至少 2 位"))
            return
        if not messagebox.askyesno(
                self.T("批量改密码"),
                self.T("将修改 %s 个分享的访问密码，继续？") % len(items)):
            return
        done = 0
        for s in items:
            try:
                self.shares.set_password(s["token"], pwd)
                done += 1
            except Exception:
                continue
        try:
            self.audit.write("local", "share_password",
                             "%s 个分享" % done,
                             note="清除密码" if not pwd else "批量设置密码")
        except Exception:
            pass
        self._refresh_shares()
        self._toast(self.T("已更新分享密码：%s 个") % done)

    def _delete_share(self):
        sel = self.share_tree.selection()
        if not sel:
            return
        if not messagebox.askyesno(self.T("删除"), self.T("删除此分享链接？")):
            return
        try:
            self.shares.delete(sel[0])
        except Exception as e:
            messagebox.showerror(self.T("失败"), str(e))
            return
        self._refresh_shares()

    # ---------- 日志 ----------
    def _build_logs(self):
        self.tab_logs.rowconfigure(0, weight=1)
        self.tab_logs.columnconfigure(0, weight=1)
        wrap = ttk.Frame(self.tab_logs)
        wrap.grid(row=0, column=0, sticky="nsew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        self.log_text = tk.Text(wrap, wrap="none", font=FONT_MONO,
                                relief="solid", borderwidth=1)
        ysb = ttk.Scrollbar(wrap, orient="vertical",
                            command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=ysb.set)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(state="disabled")

        bar = ttk.Frame(self.tab_logs)
        bar.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.log_hint = ttk.Label(bar, text=self.T("最新在上 · 最近 800 行"),
                                  style="Hint.TLabel")
        self.log_hint.pack(side="left")
        ttk.Button(bar, text=self.T("清空"), command=self._clear_logs
                   ).pack(side="right")

    def _render_logs_loop(self):
        lines = []
        while True:
            try:
                lines.append(self.logs_q.get_nowait())
            except queue.Empty:
                break
        if lines:
            self._append_logs(lines)
        self.after(self.POLL_MS, self._render_logs_loop)

    def _append_logs(self, lines):
        text = self.log_text
        text.configure(state="normal")
        for line in lines:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            text.insert("1.0", f"[{ts}] {line}\n")
        total = int(text.index("end-1c").split(".")[0])
        if total > 800:
            text.delete("801.0", "end")
        text.see("1.0")
        text.configure(state="disabled")

    def _clear_logs(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    # ================= 服务端 =================
    def start_server(self):
        if self.httpd:
            return
        self.cfg.save()
        self.audit.enabled = self.cfg.audit_enabled
        port = self.cfg.port
        httpd = None
        last_err = None
        for candidate in [port] + [p for p in range(port + 1, port + 11)]:
            old = self.cfg.port
            self.cfg.port = candidate
            try:
                httpd = create_server(self.cfg, self.logs_q, audit=self.audit,
                                      users_db=self.users_db,
                                      shares=self.shares, trash=self.trash,
                                      on_upload=self._queue_upload_notice)
                break
            except OSError as e:
                last_err = e
                self.cfg.port = old
                if getattr(e, "winerror", None) not in (10048, 10013):
                    break
        if httpd is None:
            self.cfg.port = port
            messagebox.showerror(self.T("启动失败"), str(last_err))
            return
        self.cfg.port = httpd.server_address[1]
        self.cfg.save()
        self.httpd = httpd
        self.server_thread = threading.Thread(
            target=httpd.serve_forever, kwargs={"poll_interval": 0.3},
            daemon=True, name="LanShareHTTP")
        self.server_thread.start()
        self._update_url()
        self._set_running(True)
        self._toast(f"{self.T('服务已启动')} · {self.cfg.port}")
        self._log(f"[系统] {self.T('服务已启动')} → {self._display_url()}")
        self._log(f"[系统] {self.T('别名可用，IP 为')} {self._lan_url()}")
        self._refresh_mounts()

    def stop_server(self, force=False):
        if not self.httpd:
            return True
        httpd = self.httpd
        self.httpd = None
        self.server_thread = None
        try:
            stop_server(httpd)
        except Exception as e:
            self._log(f"[警告] {self.T('停止服务出错')}: {e}")
        self._set_running(False)
        self._toast(self.T("服务已停止"))
        self._log(f"[系统] {self.T('服务已停止')}")
        self.url_var.set(self.T("启动后显示访问地址"))
        return True

    def _confirm_admin(self, action: str) -> bool:
        """停止服务/退出前验证管理员密码；没有管理员账号时放行。"""
        if not getattr(self.cfg, "admin_confirm_enabled", True):
            return True
        try:
            if self.users_db.count_admins() <= 0:
                return True
        except Exception:
            return True
        if time.monotonic() < getattr(self, "_admin_until", 0.0):
            return True
        win = tk.Toplevel(self)
        win.title(self.T("管理员验证"))
        win.geometry("380x240")
        win.resizable(False, False)
        if self.winfo_viewable():
            win.transient(self)
        body = ttk.Frame(win, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.T("要{action}，请输入管理员密码").format(
            action=self.T(action))).pack(anchor="w")
        ttk.Label(body, text=self.T("用户名")).pack(anchor="w", pady=(10, 2))
        user_var = tk.StringVar()
        ttk.Entry(body, textvariable=user_var).pack(fill="x")
        ttk.Label(body, text=self.T("密码")).pack(anchor="w", pady=(8, 2))
        pwd_var = tk.StringVar()
        pwd_entry = ttk.Entry(body, textvariable=pwd_var, show="●")
        pwd_entry.pack(fill="x")
        err = ttk.Label(body, text="", foreground="#DC2626")
        err.pack(anchor="w", pady=(6, 0))
        result = {"ok": False}

        def submit(*_):
            user = self.users_db.verify(user_var.get().strip(), pwd_var.get())
            if user and user["role"] == "admin":
                result["ok"] = True
                self._admin_until = time.monotonic() + 120
                try:
                    self.audit.write("local", "admin_" + action,
                                     user=user["username"])
                except Exception:
                    pass
                win.destroy()
            else:
                err.configure(text=self.T("账号或密码不正确，需要管理员账号"))

        btns = ttk.Frame(body)
        btns.pack(anchor="e", pady=(10, 0))
        self._dlg_button(btns, self.T("取消"), win.destroy).pack(
            side="right", padx=(8, 0))
        self._dlg_button(btns, self.T("确定"), submit, primary=True).pack(
            side="right")
        win.bind("<Return>", submit)
        win.grab_set()
        pwd_entry.focus_set()
        self.wait_window(win)
        return result["ok"]

    def _audit_pin_fail(self, kind="pin_fail"):
        try:
            self.audit.write("127.0.0.1", kind, "local", result="fail",
                             user="local")
        except Exception:
            pass

    def _pin_dialog(self, prompt: str, title: str):
        """输入一次 PIN；取消返回 None。"""
        win = tk.Toplevel(self)
        win.title(self.T(title))
        win.geometry("380x210")
        win.resizable(False, False)
        if self.winfo_viewable():
            win.transient(self)
        body = ttk.Frame(win, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.T(prompt)).pack(anchor="w")
        var = tk.StringVar()
        entry = ttk.Entry(body, textvariable=var, show="●")
        entry.pack(fill="x", pady=(10, 0))
        result = {"pin": None}

        def submit(*_):
            result["pin"] = var.get()
            win.destroy()

        btns = ttk.Frame(body)
        btns.pack(anchor="e", pady=(14, 0))
        self._dlg_button(btns, self.T("取消"), win.destroy).pack(
            side="right", padx=(8, 0))
        self._dlg_button(btns, self.T("确定"), submit, primary=True).pack(
            side="right")
        win.bind("<Return>", submit)
        win.bind("<Escape>", lambda _e: win.destroy())
        win.grab_set()
        entry.focus_set()
        self.wait_window(win)
        return result["pin"]

    def _unlock_app(self) -> bool:
        if not getattr(self.cfg, "pin_enabled", True):
            return True
        stored = (getattr(self.cfg, "app_pin_hash", "") or "").strip()
        if not stored:
            return True
        try:
            return self._lock_screen(stored)
        except Exception:
            # 锁屏只负责好看；万一截图/合成失败，退回普通 PIN 弹窗。
            for attempt in range(3):
                pin = self._pin_dialog("输入进入 PIN", "解锁 LanShare")
                if pin is None:
                    return False
                if applock.verify_pin(stored, pin):
                    return True
                messagebox.showerror(
                    self.T("PIN 不正确"),
                    self.T("PIN 不正确，还可尝试 {n} 次").format(n=2 - attempt),
                    parent=self)
            return False

    def _capture_self_image(self):
        """PrintWindow 抓自己的窗口；ImageGrab 在部分会话里会失败。"""
        try:
            import ctypes
            from ctypes import wintypes
            from PIL import Image

            class _RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                            ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            class _BITHDR(ctypes.Structure):
                _fields_ = [
                    ("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long),
                    ("biHeight", ctypes.c_long), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD),
                    ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", ctypes.c_long),
                    ("biYPelsPerMeter", ctypes.c_long),
                    ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

            class _BINFO(ctypes.Structure):
                _fields_ = [("bmiHeader", _BITHDR),
                            ("bmiColors", wintypes.DWORD * 3)]

            user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
            hwnd = self.winfo_id()
            rect = _RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            w, h = rect.right - rect.left, rect.bottom - rect.top
            if w < 100 or h < 100:
                return None
            hdc = user32.GetWindowDC(hwnd)
            mem = gdi32.CreateCompatibleDC(hdc)
            bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
            try:
                gdi32.SelectObject(mem, bmp)
                if not user32.PrintWindow(hwnd, mem, 2):
                    return None
                bi = _BINFO()
                bi.bmiHeader.biSize = ctypes.sizeof(_BITHDR)
                bi.bmiHeader.biWidth = w
                bi.bmiHeader.biHeight = h
                bi.bmiHeader.biPlanes = 1
                bi.bmiHeader.biBitCount = 32
                buf = ctypes.create_string_buffer(w * h * 4)
                if not gdi32.GetDIBits(mem, bmp, 0, h, buf,
                                       ctypes.byref(bi), 0):
                    return None
                return Image.frombuffer("RGB", (w, h), buf, "raw",
                                        "BGRX", 0, 1)
            finally:
                gdi32.DeleteObject(bmp)
                gdi32.DeleteDC(mem)
                user32.ReleaseDC(hwnd, hdc)
        except Exception:
            return None

    def _lock_screen(self, stored: str) -> bool:
        """全屏磨砂锁屏：先截当前界面，再模糊压暗，PIN 面板浮在上面。"""
        try:
            import tkinter as _tk
            from PIL import ImageEnhance, ImageFilter, ImageOps, ImageTk
        except Exception:
            return self._lock_screen_fallback(stored)
        self.update_idletasks()
        try:
            self.update()
        except Exception:
            pass
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        shot = None
        try:
            img = self._capture_self_image()
            if img is None:
                from PIL import ImageGrab
                img = ImageGrab.grab()
            img = ImageOps.fit(img, (sw, sh), method=Image.LANCZOS)
            img = img.filter(ImageFilter.GaussianBlur(18))
            img = ImageEnhance.Brightness(img).enhance(0.55)
            shot = ImageTk.PhotoImage(img)
        except Exception:
            shot = None
        win = tk.Toplevel(self)
        win.overrideredirect(True)
        win.geometry(f"{sw}x{sh}+0+0")
        win.configure(bg="#020617")
        try:
            win.attributes("-topmost", True)
        except Exception:
            pass
        if shot is not None:
            bg = tk.Label(win, image=shot, bd=0, bg="#020617")
            bg.image = shot
            bg._shot = shot
            bg.place(x=0, y=0, relwidth=1, relheight=1)
        else:
            tk.Frame(win, bg="#0B1220").place(
                x=0, y=0, relwidth=1, relheight=1)
        panel = tk.Frame(win, bg="#0F172A", bd=0,
                         highlightbackground="#334155", highlightthickness=1)
        panel.place(relx=0.5, rely=0.5, anchor="center", width=430)
        inner = tk.Frame(panel, bg="#0F172A")
        inner.pack(fill="both", expand=True, padx=26, pady=24)
        tk.Label(inner, text="LanShare", bg="#0F172A", fg="white",
                 font=(FONT_UI[0], 21, "bold")).pack(anchor="w")
        tk.Label(inner, text=self.T("输入 PIN 解锁"), bg="#0F172A",
                 fg="#94A3B8", font=(FONT_UI[0], 10)).pack(
            anchor="w", pady=(2, 18))
        var = tk.StringVar()
        entry = tk.Entry(
            inner, textvariable=var, show="●", font=(FONT_UI[0], 14),
            bg="#111C2E", fg="white", insertbackground="white",
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground="#334155", highlightcolor="#3B82F6")
        entry.pack(fill="x", ipady=9)
        err = tk.Label(inner, text="", bg="#0F172A", fg="#F87171",
                       font=(FONT_UI[0], 9), anchor="w")
        err.pack(fill="x", pady=(6, 10))
        row = tk.Frame(inner, bg="#0F172A")
        row.pack(fill="x")
        result = {"ok": False, "left": 3}

        def submit(*_e):
            if result["left"] <= 0:
                return
            if applock.verify_pin(stored, var.get()):
                result["ok"] = True
                win.destroy()
                return
            result["left"] -= 1
            self._audit_pin_fail("pin_fail")
            var.set("")
            if result["left"] <= 0:
                err.configure(text=self.T("PIN 不正确"))
                win.after(450, win.destroy)
            else:
                err.configure(text=self.T(
                    "PIN 不正确，还可尝试 {n} 次").format(
                        n=result["left"]))

        def quit_app(*_e):
            result["ok"] = False
            win.destroy()

        def mkbtn(text, command, primary=False):
            return tk.Button(
                row, text=text, command=command,
                bg="#2563EB" if primary else "#1E293B",
                fg="white",
                activebackground="#1D4ED8" if primary else "#334155",
                activeforeground="white", relief="flat", bd=0,
                padx=18, pady=8, cursor="hand2",
                font=(FONT_UI[0], 10, "bold" if primary else "normal"))

        mkbtn(self.T("解锁"), submit, True).pack(side="right")
        mkbtn(self.T("退出 LanShare"), quit_app).pack(
            side="right", padx=(0, 10))
        win.bind("<Return>", submit)
        win.bind("<Escape>", quit_app)
        win.lift()
        win.grab_set()
        entry.focus_force()
        self.wait_window(win)
        return bool(result["ok"])

    def _lock_screen_fallback(self, stored: str) -> bool:
        for attempt in range(3):
            pin = self._pin_dialog("输入进入 PIN", "解锁 LanShare")
            if pin is None:
                return False
            if applock.verify_pin(stored, pin):
                return True
            messagebox.showerror(
                self.T("PIN 不正确"),
                self.T("PIN 不正确，还可尝试 {n} 次").format(n=2 - attempt),
                parent=self)
        return False

    def _set_app_pin(self):
        stored = (getattr(self.cfg, "app_pin_hash", "") or "").strip()
        if stored:
            old = self._pin_dialog("当前 PIN", "验证进入 PIN")
            if old is None:
                return
            if not applock.verify_pin(stored, old):
                messagebox.showerror(self.T("PIN 不正确"),
                                     self.T("旧 PIN 不正确"), parent=self)
                return
        new = self._pin_dialog("新 PIN（至少 4 位，留空关闭）",
                               "设置进入 PIN")
        if new is None:
            return
        new = new.strip()
        if not new:
            if not stored:
                messagebox.showinfo(self.T("设置进入 PIN"),
                                    self.T("当前未启用进入 PIN"), parent=self)
                return
            self.cfg.app_pin_hash = ""
            self.cfg.save()
            messagebox.showinfo(self.T("设置进入 PIN"),
                                self.T("已关闭进入 PIN"), parent=self)
            return
        if len(new) < 4:
            messagebox.showerror(self.T("设置进入 PIN"),
                                 self.T("PIN 至少 4 位"), parent=self)
            return
        again = self._pin_dialog("再次输入新 PIN", "设置进入 PIN")
        if again is None:
            return
        if again != new:
            messagebox.showerror(self.T("设置进入 PIN"),
                                 self.T("两次输入不一致"), parent=self)
            return
        try:
            self.cfg.app_pin_hash = applock.set_pin(new)
            self.cfg.save()
        except (ValueError, OSError) as exc:
            messagebox.showerror(self.T("设置进入 PIN"), str(exc), parent=self)
            return
        messagebox.showinfo(
            self.T("设置进入 PIN"),
            self.T("已启用进入 PIN。下次打开程序需要输入；它只锁本机界面，不替代账号密码。"),
            parent=self)

    def toggle_server(self):
        if self.httpd:
            self.stop_server()
        else:
            self.start_server()

    def _set_running(self, running):
        self._running = running
        if running:
            self.btn_toggle.configure(
                text=self.T("停止服务"), bg="#DC2626",
                activebackground="#B91C1C", image=self._stop_img)
            self.status_dot.configure(fg="#16A34A")
            self.status_head.configure(text=self.T("运行中"), fg="#16A34A")
        else:
            self.btn_toggle.configure(
                text=self.T("启动服务"), bg="#2563EB",
                activebackground="#1D4ED8", image=self._play_img)
            self.status_dot.configure(fg="#DC2626")
            self.status_head.configure(text=self.T("已停止"), fg="#DC2626")

    def _network_tick(self):
        """网络切换/IP 变化后刷新界面地址与 mDNS。"""
        if self._exiting:
            return
        try:
            if not getattr(self.cfg, "lan_ip", "").strip():
                ip = self._detect_ip()
                if ip and ip != "127.0.0.1" and ip != self._last_lan_ip:
                    old = self._last_lan_ip
                    self._last_lan_ip = ip
                    self.local_ip = ip
                    self._update_url()
                    mdns = getattr(self.httpd, "_mdns", None) if self.httpd else None
                    if mdns is not None:
                        try:
                            mdns.refresh()
                        except Exception:
                            pass
                    self._log(f"[网络] 本机 IP 已变化：{old} → {ip}")
                    self._toast(self.T("网络已变化，已更新访问地址"))
        except Exception:
            pass
        if not self._exiting:
            self.after(5000, self._network_tick)

    def _update_url(self):
        ip = f"{self.local_ip}:{self.cfg.port}"
        alias = self._alias_url()
        alias_ok = bool(alias) and mdns_resolve(
            f"{self.cfg.mdns_hostname}.local", self.cfg.port)
        public = self._public_url()
        shown = public or (alias.rstrip("/") if alias_ok else self.T("不可用"))
        self.alias_var.set(shown)
        self.ip_var.set(ip)
        try:
            self.btn_copy_alias.configure(
                text=self.T("复制域名") if public else self.T("复制别名"),
                state="normal" if (public or alias_ok) else "disabled")
            self.btn_copy_ip.configure(state="normal")
            self.port_head.configure(text=f":{self.cfg.port}")
        except Exception:
            pass
        if not self.httpd:
            self.url_var.set(self.T("启动后显示访问地址"))
            return
        self.url_var.set(self._display_url())

    def _copy_alias(self):
        alias = self._public_url() or self._alias_url()
        if not alias:
            return
        self.clipboard_clear()
        self.clipboard_append(alias)
        msg = (self.T("已复制域名地址") if self._public_url()
               else self.T("已复制别名地址"))
        self._log(f"[系统] {msg} {alias}")
        self._toast(msg)


    def _discovery_dialog(self):
        win = tk.Toplevel(self)
        win.title(self.T("局域网发现…"))
        win.geometry("620x430")
        win.transient(self)
        body = ttk.Frame(win, padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=self.T("同一局域网内运行 LanShare 的设备：")).pack(anchor="w")
        cols = ("name", "addr", "version", "status")
        tree = ttk.Treeview(body, columns=cols, show="headings", height=10)
        for c, w in (("name", 190), ("addr", 210), ("version", 80), ("status", 120)):
            tree.heading(c, text=self.T({"name": "设备名", "addr": "地址",
                                         "version": "版本", "status": "状态"}[c]))
            tree.column(c, width=w, anchor="w")
        tree.pack(fill="both", expand=True, pady=(8, 8))
        status = ttk.Label(body, text=self.T("正在扫描…"))
        status.pack(anchor="w")
        peers = []
        store = NearbyStore()

        def fill():
            tree.delete(*tree.get_children())
            online = [p for p in peers if not p.get("_offline")]
            offline = [p for p in peers if p.get("_offline")]
            for p in online:
                tree.insert("", "end", values=(p.get("name") or p.get("host") or "",
                                               p.get("url", ""),
                                               p.get("version") or "",
                                               self.T("在线")))
            for p in offline:
                try:
                    when = time.strftime("%m-%d %H:%M", time.localtime(
                        float(p.get("last_seen") or 0)))
                except (OSError, ValueError):
                    when = ""
                tree.insert("", "end", values=(p.get("name") or "",
                                               p.get("url", ""),
                                               p.get("version") or "",
                                               self.T("离线") + (" · " + when if when else "")))
            status.configure(text=(self.T("发现 %d 台设备") % len(online)
                                   if online else self.T("未发现其他设备"))
                             + (self.T(" · 最近 %d 台") % len(offline) if offline else ""))

        def scan():
            try:
                found = discovery.discover(3.5)
            except Exception:
                found = []
            try:
                store.remember(found)
                online_urls = {str(p.get("url") or "") for p in found}
                recent = store.recent(exclude=online_urls, limit=20)
            except Exception:
                recent = []
            for p in recent:
                p = dict(p)
                p["_offline"] = True
                found.append(p)
            peers[:] = found
            try:
                win.after(0, fill)
            except Exception:
                pass

        def open_selected(_evt=None):
            sel = tree.selection()
            if sel:
                vals = tree.item(sel[0], "values")
                if len(vals) > 3 and str(vals[3]).startswith(self.T("离线")):
                    return
                if len(vals) > 1 and vals[1]:
                    webbrowser.open(vals[1])

        ttk.Button(body, text=self.T("刷新"), command=lambda: threading.Thread(
            target=scan, daemon=True).start()).pack(side="left")
        ttk.Button(body, text=self.T("打开"), command=open_selected).pack(side="left", padx=8)
        ttk.Button(body, text=self.T("关闭"), command=win.destroy).pack(side="right")
        tree.bind("<Double-1>", open_selected)
        threading.Thread(target=scan, daemon=True).start()

    def _network_diag(self):
        """检查端口、防火墙、WebClient、WebDAV，给出可执行建议。"""
        import urllib.request
        lines = [f"本机地址：{self.local_ip or '-'}:{self.cfg.port}"]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.settimeout(1.5)
            sock.bind(("0.0.0.0", int(self.cfg.port)))
            lines.append(f"[OK] 端口 {self.cfg.port} 可绑定")
        except OSError as e:
            if self.httpd is not None:
                lines.append(f"[OK] 端口 {self.cfg.port} 正由 LanShare 使用")
            else:
                lines.append(f"[!] 端口 {self.cfg.port} 被占用：{e}")
        finally:
            sock.close()
        try:
            out = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule",
                 'name=LanShare'], capture_output=True, text=True,
                timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if "LanShare" in (out.stdout or ""):
                lines.append("[OK] 找到防火墙规则 LanShare")
            else:
                lines.append("[!] 未找到 LanShare 防火墙规则；首次启动弹窗时请允许专用网络")
        except Exception as e:
            lines.append(f"[!] 防火墙检查失败：{e}")
        try:
            out = subprocess.run(["sc", "query", "WebClient"],
                                  capture_output=True, text=True, timeout=8,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            txt = out.stdout or ""
            running = "RUNNING" in txt.upper()
            lines.append(("[OK] WebClient 正在运行" if running
                          else "[!] WebClient 未运行；映射盘前需启动该服务"))
        except Exception as e:
            lines.append(f"[!] WebClient 检查失败：{e}")
        if getattr(self.cfg, "webdav_enabled", True):
            url = f"http://127.0.0.1:{self.cfg.port}/dav/"
            try:
                req = urllib.request.Request(url, method="PROPFIND",
                                             headers={"Depth": "0"})
                with urllib.request.urlopen(req, timeout=3) as r:
                    lines.append(f"[OK] WebDAV 响应 HTTP {r.status}")
            except Exception as e:
                code = getattr(e, "code", "")
                lines.append(f"[!] WebDAV 探测：{code or e}（401 属正常，需登录）")
        else:
            lines.append("[i] WebDAV 已关闭")
        lines.append("")
        lines.append("建议：局域网映射用 https://IP:端口/dav/；"
                     "HTTP 映射需 BasicAuthLevel=2（管理员）。")
        win = tk.Toplevel(self)
        win.title(self.T("网络诊断"))
        win.geometry("640x430")
        win.transient(self)
        txt = tk.Text(win, wrap="word", padx=12, pady=12)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")
        ttk.Button(win, text=self.T("关闭"), command=win.destroy).pack(
            anchor="e", padx=12, pady=8)

    def _webdav_dialog(self):
        """WebDAV 开关、地址与挂载说明。"""
        win = tk.Toplevel(self)
        win.title(self.T("WebDAV 配置"))
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        body = ttk.Frame(win, padding=16)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text=self.T(
            "浏览器上传之外，资源管理器/手机文件管理器可把共享挂成网盘，像本地磁盘一样读写。"),
            style="Hint.TLabel", wraplength=560, justify="left").grid(
                row=0, column=0, columnspan=2, sticky="w")

        enabled = tk.BooleanVar(value=bool(getattr(self.cfg, "webdav_enabled", True)))
        ttk.Checkbutton(body, text=self.T("启用 WebDAV"),
                        variable=enabled).grid(row=1, column=0, sticky="w",
                                               pady=(12, 4))

        url = self._lan_url() + "dav/"
        ttk.Label(body, text=self.T("WebDAV 地址")).grid(
            row=2, column=0, sticky="w", pady=(10, 0))
        u = tk.Entry(body, width=56, font=FONT_MONO)
        u.insert(0, url)
        u.configure(state="readonly")
        u.grid(row=3, column=0, sticky="we", pady=(3, 0))
        ttk.Button(body, text=self.T("复制地址"), command=lambda: (
            self.clipboard_clear(), self.clipboard_append(url),
            self._toast(self.T("已复制 WebDAV 地址")))).grid(
                row=3, column=1, padx=(8, 0))

        tips = (
            self.T("Windows：资源管理器 → 映射网络驱动器 → 文件夹填上面的地址；"
                   "用户名和密码就是 LanShare 账号。"),
            self.T("Windows 若提示无权限：把 WebClient 的 BasicAuthLevel 改为 2，"
                   "或改用 rclone / WinSCP。"),
            self.T("可靠性实验室可把测试日志、原始数据直接写到挂载盘，"
                   "删除的文件同样进回收站。"),
        )
        for i, line in enumerate(tips):
            ttk.Label(body, text=line, style="Hint.TLabel", wraplength=560,
                      justify="left").grid(row=4 + i, column=0, columnspan=2,
                                           sticky="w", pady=(8 if i == 0 else 2, 0))

        bar = ttk.Frame(body)
        bar.grid(row=8, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(bar, text=self.T("关闭"), command=win.destroy).pack(
            side="right", padx=(8, 0))
        ttk.Button(bar, text=self.T("保存 WebDAV 设置"),
                   command=lambda: self._save_webdav(enabled.get(), win)).pack(
                       side="right")

    def _save_webdav(self, enabled, win):
        old = bool(getattr(self.cfg, "webdav_enabled", True))
        self.cfg.webdav_enabled = bool(enabled)
        self.cfg.save()
        win.destroy()
        if self.httpd and bool(enabled) != old:
            self._log(f"[系统] {self.T('WebDAV 设置已保存，正在重启服务…')}")
            self.stop_server(force=True)
            self.after(400, self.start_server)
        else:
            self._log(f"[系统] {self.T('WebDAV 设置已保存')}")

    def _domain_dialog(self):
        """配置对外域名，并一键写入 AdGuard Home DNS 重写。"""
        win = tk.Toplevel(self)
        win.title(self.T("域名与 DNS…"))
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)

        body = ttk.Frame(win, padding=16)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text=self.T("访问域名（可选）"),
                  style="Hint.TLabel").grid(row=0, column=0, sticky="w")
        host = tk.StringVar(value=getattr(self.cfg, "public_host", ""))
        ttk.Entry(body, textvariable=host, width=46).grid(
            row=1, column=0, columnspan=2, sticky="we", pady=(3, 2))
        ttk.Label(body, text=self.T("例如 lanshare.lan"),
                  style="Hint.TLabel").grid(row=2, column=0, sticky="w")

        ttk.Label(body, text=self.T("本机 IP（可选）"),
                  style="Hint.TLabel").grid(row=3, column=0, sticky="w",
                                            pady=(10, 0))
        lan = tk.StringVar(value=getattr(self.cfg, "lan_ip", ""))
        ttk.Entry(body, textvariable=lan, width=30).grid(
            row=4, column=0, sticky="w", pady=(3, 0))
        ttk.Label(body, text=self.T("多网卡时手动选一个"),
                  style="Hint.TLabel").grid(row=4, column=1, sticky="w",
                                            padx=(8, 0))

        ttk.Separator(body).grid(row=5, column=0, columnspan=2,
                                 sticky="we", pady=12)
        ttk.Label(body, text=self.T(
            "AdGuard Home 只对用它做 DNS 的设备生效；没有 AG 时用 hosts 脚本。"),
            style="Hint.TLabel", wraplength=460).grid(
                row=6, column=0, columnspan=2, sticky="w")
        
        ttk.Label(body, text="AdGuard Home",
                  style="Section.TLabel").grid(row=7, column=0, sticky="w")
        ag_url = tk.StringVar(value=getattr(self.cfg, "adguard_url", ""))
        ag_user = tk.StringVar(value=getattr(self.cfg, "adguard_user", ""))
        ag_pwd = tk.StringVar(value=getattr(self.cfg, "adguard_password", ""))
        ag_dom = tk.StringVar(value=getattr(self.cfg, "adguard_domain", ""))
        for i, (label, var, show) in enumerate((
                (self.T("AdGuard 地址"), ag_url, None),
                (self.T("用户名"), ag_user, None),
                (self.T("密码"), ag_pwd, "*"),
                (self.T("DNS 重写域名"), ag_dom, None))):
            r = 8 + i * 2
            ttk.Label(body, text=label, style="Hint.TLabel").grid(
                row=r, column=0, sticky="w", pady=(6 if i else 4, 0))
            ttk.Entry(body, textvariable=var, width=46,
                      show=show or "").grid(
                row=r + 1, column=0, columnspan=2, sticky="we", pady=(3, 0))

        auto = tk.BooleanVar(value=bool(getattr(self.cfg, "adguard_auto", 0)))
        ttk.Checkbutton(body, text=self.T("启动时自动同步"),
                        variable=auto).grid(row=16, column=0, columnspan=2,
                                            sticky="w", pady=(10, 0))

        status = tk.StringVar(value="")
        ttk.Label(body, textvariable=status, style="Hint.TLabel",
                  wraplength=460).grid(row=17, column=0, columnspan=2,
                                       sticky="w", pady=(8, 0))

        def save(notify=True):
            self.cfg.public_host = host.get().strip().strip("/")
            self.cfg.lan_ip = lan.get().strip()
            self.cfg.adguard_url = ag_url.get().strip()
            self.cfg.adguard_user = ag_user.get().strip()
            self.cfg.adguard_password = ag_pwd.get()
            self.cfg.adguard_domain = ag_dom.get().strip()
            self.cfg.adguard_auto = bool(auto.get())
            self.cfg.save()
            self.local_ip = self.cfg.lan_ip or self._detect_ip()
            self._update_url()
            status.set(self.T("已保存"))
            if notify:
                self._log(f"[系统] 域名配置已保存：{self.cfg.public_host or '—'}")

        def do_sync():
            save(notify=False)
            ok, msg = dns_sync.sync_rewrite(self.cfg, self.local_ip)
            status.set(msg)
            self._log(f"[系统] AdGuard 同步：{msg}")
            if ok:
                messagebox.showinfo(self.T("同步结果"), msg, parent=win)
            else:
                messagebox.showwarning(self.T("同步失败"), msg, parent=win)

        def do_hosts():
            save(notify=False)
            domain = (self.cfg.public_host or self.cfg.adguard_domain
                      or f"{self.cfg.mdns_hostname}.local")
            path = filedialog.asksaveasfilename(
                parent=win, title=self.T("生成 hosts 脚本…"),
                defaultextension=".bat", initialfile="LanShare-hosts.bat",
                filetypes=[("Windows 脚本", "*.bat"), ("所有文件", "*.*")])
            if not path:
                return
            dns_sync.write_hosts_bat(path, domain, self.local_ip)
            status.set(self.T("已生成 hosts 脚本"))
            messagebox.showinfo(
                self.T("生成 hosts 脚本…"),
                self.T("用管理员身份运行它，即可让这台电脑解析域名。"),
                parent=win)

        def do_once():
            if not host.get().strip():
                host.set(dns_sync.suggest_domain())
            dom = host.get().strip().strip("/")
            if dom and "." not in dom:
                dom += ".lan"
                host.set(dom)
            if dom:
                ag_dom.set(dom)
            if not ag_url.get().strip():
                guess = dns_sync.guess_gateway_url(
                    lan.get().strip() or self.local_ip)
                if guess:
                    ag_url.set(guess)
            save(notify=False)
            try:
                mode, msg, path = dns_sync.configure_domain(
                    self.cfg, dom, self.local_ip)
            except Exception as e:
                messagebox.showwarning(self.T("一键配置"), str(e), parent=win)
                return
            status.set(msg)
            if mode == "ag":
                self._log(f"[系统] 一键配置域名成功：{msg}")
                messagebox.showinfo(self.T("一键配置"), msg, parent=win)
                return
            self._log(f"[系统] 一键配置未连上 AG：{msg}")
            tip = self.T("未连接 AdGuard，已生成 hosts 脚本：") + "\n" + path
            status.set(tip)
            messagebox.showinfo(self.T("一键配置"), tip, parent=win)

        btns = ttk.Frame(body)
        btns.grid(row=18, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(btns, text=self.T("一键配置"), style="Accent.TButton",
                   command=do_once).pack(side="left")
        ttk.Button(btns, text=self.T("保存"),
                   command=save).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text=self.T("同步到 AdGuard"),
                   command=do_sync).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text=self.T("生成 hosts"),
                   command=do_hosts).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text=self.T("关闭"),
                   command=win.destroy).pack(side="right")

        body.columnconfigure(0, weight=1)
        win.update_idletasks()
        try:
            win.geometry(f"+{self.winfo_rootx() + 140}+{self.winfo_rooty() + 100}")
        except Exception:
            pass

    def _copy_ip(self):
        ip = self._lan_url()
        self.clipboard_clear()
        self.clipboard_append(ip)
        self._log(f"[系统] {self.T('已复制 IP 地址')} {ip}")
        self._toast(self.T("已复制 IP 地址"))

    def _copy_url(self):
        url = self._lan_url() if self.httpd else ""
        if not url:
            return
        self.clipboard_clear()
        self.clipboard_append(url)
        self._log(f"[系统] {self.T('已复制访问地址')}")
        self._toast(self.T("已复制访问地址"))

    def _open_browser(self):
        url = self._lan_url() if self.httpd else ""
        if not url:
            messagebox.showinfo(self.T("提示"), self.T("请先启动服务"))
            return
        try:
            from server import issue_local_ticket
            token = issue_local_ticket()
            port = self.httpd.server_address[1]
            webbrowser.open(f"{self._scheme()}://127.0.0.1:{port}/__local__/{token}")
        except Exception:
            webbrowser.open(url)

    def _show_qr(self):
        url = self._lan_url() if self.httpd else ""
        if not url:
            return
        if self._qr_win is not None:
            try:
                self._qr_win.destroy()
            except tk.TclError:
                pass
            self._qr_win = None
        win = tk.Toplevel(self)
        win.title(self.T("扫码访问"))
        win.transient(self)
        win.resizable(False, False)
        self._qr_win = win
        photo = None
        try:
            img = qrcode.make(url).get_image().convert("RGB")
            photo = tk.PhotoImage(data=self._pil_to_png(img))
        except Exception:
            photo = None
        if photo is not None:
            label = ttk.Label(win, image=photo)
            label.image = photo
            label.pack(padx=16, pady=12)
        else:
            ttk.Label(win, text=self.T("未安装 qrcode/Pillow，无法生成二维码")
                      ).pack(padx=16, pady=16)
        ttk.Label(win, text=url).pack(padx=16, pady=(0, 6))
        ttk.Button(win, text=self.T("关闭"), command=win.destroy).pack(
            pady=(0, 12))

    @staticmethod
    def _pil_to_png(img):
        import base64
        import io as _io
        buf = _io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue())

    # ================= 状态栏 / 指标 =================
    def _build_statusbar(self):
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        bar = ttk.Frame(self, padding=(12, 4))
        bar.pack(side="bottom", fill="x")
        self.status_metrics = ttk.Label(bar, text="", style="Status.TLabel")
        self.status_metrics.pack(side="left")
        self.status_cache = ttk.Label(bar, text="", style="Hint.TLabel")
        self.status_cache.pack(side="right", padx=(8, 0))
        self.status_ip = ttk.Label(bar, text="", style="Hint.TLabel")
        self.status_ip.pack(side="right")
        self._update_status()

    def _update_status(self):
        running = bool(self.httpd)
        state = self.T("运行中") if running else self.T("已停止")
        self.status_ip.configure(
            text=f"{self.T('本机地址')}: {self.local_ip}:{self.cfg.port}")
        self._update_cache_label()
        self.status_cache.configure(text="")
        try:
            self._update_url()
        except Exception:
            pass
        try:
            self.status_dot.configure(fg="#16A34A" if running else "#DC2626")
            self.status_head.configure(
                text=state, fg="#16A34A" if running else "#DC2626")
            self.port_head.configure(text=f":{self.cfg.port}")
        except Exception:
            pass

    def _metrics_loop(self):
        try:
            if self.httpd:
                handler = getattr(self.httpd.RequestHandlerClass, "func", None)
                snap = handler.metrics.snapshot() if handler else {}
                self.status_metrics.configure(
                    text=f"{self.T('上传')} {snap.get('uploads_total', 0)} · "
                         f"{self.T('下载')} {snap.get('downloads_total', 0)} · "
                         f"{self.T('活跃')} {snap.get('active', 0)}")
        except Exception:
            pass
        self.after(1500, self._metrics_loop)

    def _health_loop(self):
        if self.httpd and self.server_thread and not self.server_thread.is_alive():
            self._log(f"[警告] {self.T('服务线程退出，尝试自动重启')}")
            self.httpd = None
            self.after(1000, self.start_server)
        self._update_status()
        self.after(3000, self._health_loop)

    # ================= 自检 / 首启 =================
    def _bootstrap_admin(self):
        pwd = self.users_db.ensure_admin()
        if pwd:
            messagebox.showinfo(
                self.T("首次运行"),
                f"{self.T('已创建管理员账号')}\n\nadmin / {pwd}\n\n"
                f"{self.T('请妥善保存，登录后可修改。')}")

    def _self_check(self):
        for m in list(self.cfg.mounts or []):
            path = m.get("path") or ""
            if not path:
                continue
            if not os.path.isdir(path):
                try:
                    os.makedirs(path, exist_ok=True)
                    self._log(f"[系统] {self.T('已创建共享目录')} {path}")
                except OSError:
                    self._log(f"[警告] {self.T('共享位置不可用')}: {path}")
        self._refresh_mounts()

    def _maybe_first_run(self):
        """首次运行向导：选共享目录 → 端口 → 建管理员，一次搞定。"""
        if not getattr(self, "_first_run", False):
            return
        self._first_run = False

        win = tk.Toplevel(self)
        win.title(self.T("首次运行向导"))
        win.transient(self)
        win.resizable(False, False)
        win.geometry("520x560")
        win.configure(background="#F6F7F9")
        win.grab_set()

        tk.Label(win, text=self.T("欢迎使用 LanShare"),
                 font=(FONT_UI[0], 14, "bold"), bg="#F6F7F9",
                 fg="#111827").pack(anchor="w", padx=20, pady=(16, 2))
        tk.Label(win, text=self.T("三步完成：选共享目录、定端口、建管理员。"),
                 bg="#F6F7F9", fg="#6B7280").pack(anchor="w", padx=20)

        form = tk.Frame(win, bg="#F6F7F9")
        form.pack(fill="x", padx=20, pady=12)
        form.columnconfigure(1, weight=1)

        dir_var = tk.StringVar(value=self.cfg.share_dir)
        port_var = tk.StringVar(value=str(self.cfg.port))
        user_var = tk.StringVar(value="admin")
        pwd_var = tk.StringVar()
        pwd2_var = tk.StringVar()
        login_var = tk.BooleanVar(value=bool(self.cfg.require_login))
        https_var = tk.BooleanVar(value=bool(getattr(self.cfg, "tls_enabled", False)))
        pin_var = tk.StringVar()
        pin2_var = tk.StringVar()
        need_admin = not self.users_db.has_users()

        def row(r, label, widget):
            tk.Label(form, text=label, bg="#F6F7F9",
                     fg="#374151").grid(row=r, column=0, sticky="w",
                                        pady=4, padx=(0, 8))
            widget.grid(row=r, column=1, sticky="ew", pady=4)

        e_dir = ttk.Entry(form, textvariable=dir_var)
        row(0, self.T("共享目录"), e_dir)
        ttk.Button(form, text=self.T("浏览…"),
                   command=lambda: self._pick_into(dir_var)
                   ).grid(row=0, column=2, padx=(6, 0))
        row(1, self.T("端口"), ttk.Entry(form, textvariable=port_var,
                                        width=10))
        nxt = 2
        if need_admin:
            row(nxt, self.T("管理员用户名"), ttk.Entry(form, textvariable=user_var,
                                                  width=18))
            nxt += 1
            row(nxt, self.T("密码（至少 6 位）"),
                ttk.Entry(form, textvariable=pwd_var, show="*", width=18))
            nxt += 1
            row(nxt, self.T("再输一次"),
                ttk.Entry(form, textvariable=pwd2_var, show="*", width=18))
            nxt += 1
        tk.Checkbutton(form, text=self.T("需要登录后才能访问"),
                       variable=login_var, bg="#F6F7F9",
                       activebackground="#F6F7F9",
                       fg="#374151").grid(row=nxt, column=1,
                                          sticky="w", pady=2)
        nxt += 1
        tk.Checkbutton(form, text=self.T("启用 HTTPS / TLS（自签证书）"),
                       variable=https_var, bg="#F6F7F9",
                       activebackground="#F6F7F9",
                       fg="#374151").grid(row=nxt, column=1,
                                          sticky="w", pady=2)
        nxt += 1
        row(nxt, self.T("本机 PIN（可选，4 位以上）"),
            ttk.Entry(form, textvariable=pin_var, show="*", width=18))
        nxt += 1
        row(nxt, self.T("再输一次 PIN"),
            ttk.Entry(form, textvariable=pin2_var, show="*", width=18))

        err = tk.Label(win, text="", bg="#F6F7F9", fg="#DC2626",
                       anchor="w")
        err.pack(fill="x", padx=20)

        def finish():
            path = dir_var.get().strip()
            if not path:
                err.configure(text=self.T("请选择共享目录"))
                return
            try:
                os.makedirs(path, exist_ok=True)
                if not os.path.isdir(path):
                    raise OSError(path)
            except OSError:
                err.configure(text=self.T("目录不存在"))
                return
            try:
                port = int(port_var.get())
                if not 1 <= port <= 65535:
                    raise ValueError
            except ValueError:
                err.configure(text=self.T("端口范围 1-65535"))
                return
            if need_admin:
                name = user_var.get().strip()
                pwd, pwd2 = pwd_var.get(), pwd2_var.get()
                if not name or len(pwd) < 6:
                    err.configure(text=self.T("用户名不能为空，密码至少 6 位"))
                    return
                if pwd != pwd2:
                    err.configure(text=self.T("两次输入不一致"))
                    return
            pin, pin2 = pin_var.get().strip(), pin2_var.get().strip()
            if pin or pin2:
                if len(pin) < 4:
                    err.configure(text=self.T("PIN 至少 4 位"))
                    return
                if pin != pin2:
                    err.configure(text=self.T("两次输入不一致"))
                    return
            if https_var.get():
                self.cfg.tls_enabled = True
                if not self._prepare_cert():
                    self.cfg.tls_enabled = False
                    https_var.set(False)
                    return
            self.cfg.port = port
            self.cfg.require_login = bool(login_var.get())
            if pin:
                self.cfg.app_pin_hash = applock.set_pin(pin)
                self.cfg.pin_enabled = True
            self.cfg.mounts = set_default_path(self.cfg.mounts, path)
            self.cfg.share_dir = path
            self.cfg.save()
            if need_admin:
                try:
                    self.users_db.create_user(name, pwd, "admin")
                except ValueError as exc:
                    err.configure(text=str(exc))
                    return
            self._refresh_mounts()
            self._refresh_users()
            self._load_settings_into_ui()
            self._log(f"[系统] {self.T('首次运行向导已完成')}")
            win.destroy()

        def skip():
            self.cfg.save()
            win.destroy()

        bar = tk.Frame(win, bg="#F6F7F9")
        bar.pack(fill="x", padx=20, pady=(6, 14))
        ttk.Button(bar, text=self.T("跳过"), command=skip).pack(side="left")
        ttk.Button(bar, text=self.T("完成"), command=finish).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", skip)
        try:
            win.wait_visibility()
            win.focus_force()
        except Exception:
            pass

    def _set_share_root(self, path):
        path = os.path.abspath(path)
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            pass
        self.cfg.mounts = set_default_path(self.cfg.mounts, path)
        self.cfg.share_dir = path
        self.cfg.save()
        self._refresh_mounts()
        self._log(f"[系统] {self.T('共享目录设为')} {path}")

    # ================= 托盘 / 关闭 =================
    def _on_unmap(self, event):
        if self._hiding or getattr(event, "widget", None) is not self:
            return
        try:
            if self.state() == "iconic":
                self._hiding = True
                self.after(120, self._hide_to_tray)
        except tk.TclError:
            pass

    def _queue_upload_notice(self, name, size):
        try:
            with self._upload_notice_lock:
                self._upload_notices.append((str(name), int(size or 0)))
        except Exception:
            pass

    def _poll_upload_notices(self):
        items = []
        try:
            with self._upload_notice_lock:
                if self._upload_notices:
                    items = self._upload_notices
                    self._upload_notices = []
        except Exception:
            items = []
        if items:
            total = sum(n for _, n in items)
            if len(items) == 1:
                title = self.T("上传完成")
                body = f"{items[0][0]} · {_mb(total)}"
            else:
                title = self.T("上传完成")
                body = f"{len(items)} {self.T('个文件')} · {_mb(total)}"
            hidden = self.state() == "withdrawn"
            if hidden and self.tray is not None:
                try:
                    self.tray.notify(body, title)
                except Exception:
                    pass
            else:
                self._toast(f"{title}：{body}")
        self.after(1200, self._poll_upload_notices)

    def _set_tray_icon(self):
        if not HAS_TRAY or self.tray is not None:
            return
        try:
            img = Image.open(self._asset("logo64.png")).convert("RGB")
        except Exception:
            img = Image.new("RGB", (64, 64), (37, 99, 235))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([14, 14, 50, 50], radius=10,
                                fill=(255, 255, 255))
            d.rounded_rectangle([26, 26, 38, 38], radius=4,
                                fill=(37, 99, 235))

        menu = pystray.Menu(
            pystray.MenuItem(lambda i: self.T("打开主界面"),
                             lambda i, it: self.after(0, self._restore),
                             default=True),
            pystray.MenuItem(lambda i: self.T("打开浏览器"),
                             lambda i, it: self.after(0, self._open_browser)),
            pystray.MenuItem(lambda i: self.T("复制访问地址"),
                             lambda i, it: self.after(0, self._copy_url)),
            pystray.MenuItem(lambda i: self.T("打开共享目录"),
                             lambda i, it: self.after(0, self._open_shared)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda i: self.T("启动服务"),
                             lambda i, it: self.after(0, self.start_server),
                             enabled=lambda i: self.httpd is None),
            pystray.MenuItem(lambda i: self.T("停止服务"),
                             lambda i, it: self.after(0, self.stop_server),
                             enabled=lambda i: self.httpd is not None),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda i: self.T("退出"),
                             lambda i, it: self.after(0, self._quit),
                             enabled=lambda i: not self._exiting),
        )
        self.tray = pystray.Icon("LanShare", img, "LanShare", menu)
        threading.Thread(target=self.tray.run, daemon=True,
                         name="LanShareTray").start()

    def _hide_to_tray(self):
        if not HAS_TRAY:
            self._quit()
            return
        self._auth_until = 0.0
        self._admin_until = 0.0
        self._set_tray_icon()
        self.withdraw()
        if not self._tray_notified:
            self._tray_notified = True
            try:
                self.tray.notify(self.T("双击托盘图标可重新打开窗口"),
                                 self.T("已最小化到系统托盘"))
            except Exception:
                pass
        self._hiding = False

    def _ask_pin_for_entry(self) -> bool:
        if not hasattr(self, "_auth_until"):
            self._auth_until = 0.0
        """从托盘进入：设了 PIN 就用 PIN，不再要管理员密码。"""
        if not getattr(self.cfg, "pin_enabled", True):
            return True
        stored = (getattr(self.cfg, "app_pin_hash", "") or "").strip()
        if not stored:
            return True
        if time.monotonic() < getattr(self, "_auth_until", 0.0):
            return True
        for attempt in range(3):
            pin = self._pin_dialog("输入进入 PIN", "解锁 LanShare")
            if pin is None:
                return False
            if applock.verify_pin(stored, pin):
                self._auth_until = time.monotonic() + 180
                self._admin_until = time.monotonic() + 120
                return True
            self._audit_pin_fail("pin_fail")
            if attempt < 2:
                time.sleep(1 + attempt * 2)
            messagebox.showerror(
                self.T("PIN 不正确"),
                self.T("PIN 不正确，还可尝试 {n} 次").format(n=2 - attempt),
                parent=self)
        return False

    def _note_activity(self, _event=None):
        self._last_activity = time.monotonic()

    def _lock_now(self):
        if self._exiting or not self.winfo_viewable():
            return
        self._toast(self.T("已锁定，点击托盘图标解锁"))
        self._hide_to_tray()

    def _idle_tick(self):
        try:
            mins = int(getattr(self.cfg, "idle_lock_min", 0) or 0)
            if (mins > 0 and not self._exiting and self.winfo_viewable()
                    and time.monotonic() - getattr(self, "_last_activity", 0) >= mins * 60):
                self._lock_now()
        except Exception:
            pass
        finally:
            if not self._exiting:
                self.after(30000, self._idle_tick)

    def _restore(self):
        if not self._ask_pin_for_entry():
            return
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(120, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def _pending_upload_count(self) -> int:
        try:
            root = srv.UPLOAD_TMP
            if not os.path.isdir(root):
                return 0
            return sum(1 for n in os.listdir(root)
                       if os.path.isdir(os.path.join(root, n))
                       and n not in ("index", "hashes"))
        except OSError:
            return 0

    def _quit(self):
        if self._exiting:
            return
        if not self._confirm_admin("退出"):
            return
        pending = self._pending_upload_count()
        if pending:
            if not messagebox.askyesno(
                    self.T("退出"),
                    self.T("还有 %s 个未完成上传；退出后分片会保留，下次启动可继续。现在退出？")
                    % pending):
                return
        self._exiting = True
        if pending:
            self._log(f"[系统] {self.T('未完成上传分片已保留')}：{pending}")
        thread = self.server_thread
        try:
            if self.httpd:
                self._log(f"[系统] {self.T('正在停止服务并退出…')}")
            self.stop_server(force=True)
        except Exception:
            pass
        if thread is not None and thread.is_alive():
            try:
                thread.join(5)
            except Exception:
                pass
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:
                pass
        try:
            self.users_db.close()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

    # ================= 语言 / 自启 / 关于 =================
    def _switch_language(self, code):
        code = i18n.norm_lang(code)
        if code == i18n.norm_lang(self.cfg.language):
            return
        self.cfg.language = code
        self.cfg.save()
        i18n.set_lang(code)
        tab = self.nb.index(self.nb.select()) if hasattr(self, "nb") else 0
        self._rebuild_ui(tab)

    def _rebuild_ui(self, tab_index=0):
        for w in list(self.winfo_children()):
            if isinstance(w, tk.Menu):
                continue
            w.destroy()
        self.title(self.T(APP_TITLE))
        self._build_menu()
        self._build_header()
        self._build_toolbar()
        self._build_body()
        self._build_statusbar()
        for i in range(len(self.nb.tabs())):
            pass
        try:
            self.nb.select(tab_index)
        except tk.TclError:
            pass
        self._load_settings_into_ui()
        self._update_url()
        self._set_running(bool(self.httpd))
        self._refresh_mounts()
        self._refresh_users()
        self._refresh_audit()
        self._refresh_shares()

    def _autostart_enabled(self):
        if winreg is None:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, RUN_NAME)
                return True
        except OSError:
            return False

    def _set_autostart(self, enable):
        if winreg is None:
            return
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as k:
                if enable:
                    exe = sys.executable
                    script = os.path.abspath(
                        os.path.join(os.path.dirname(__file__), "main.py"))
                    cmd = f'"{exe}" "{script}"'
                    winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(k, RUN_NAME)
                    except OSError:
                        pass
        except OSError as e:
            messagebox.showerror(self.T("失败"), str(e))

    def _help_manual(self):
        import manual
        win = tk.Toplevel(self)
        win.title(self.T("使用说明书"))
        win.geometry("980x680")
        win.minsize(760, 480)
        win.transient(self)
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body, width=220)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        ttk.Label(left, text=self.T("目录")).pack(anchor="w", pady=(0, 6))
        qvar = tk.StringVar()
        ttk.Entry(left, textvariable=qvar).pack(fill="x", pady=(0, 8))
        box = tk.Listbox(left, activestyle="none", exportselection=False,
                         relief="flat", highlightthickness=0,
                         bg="#F8FAFC", fg="#111827",
                         selectbackground="#2563EB", selectforeground="white",
                         font=(FONT_UI[0], 10))
        box.pack(fill="both", expand=True)
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        txt = tk.Text(right, wrap="word", relief="flat", padx=20, pady=16,
                      bg="#FFFFFF", fg="#111827", font=(FONT_UI[0], 10),
                      spacing1=2, spacing3=6)
        sb = ttk.Scrollbar(right, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("h2", font=(FONT_UI[0], 15, "bold"),
                          foreground="#111827", spacing1=4, spacing3=10)
        txt.tag_configure("h3", font=(FONT_UI[0], 11, "bold"),
                          foreground="#1D4ED8", spacing1=10, spacing3=2)
        txt.tag_configure("p", font=(FONT_UI[0], 10), lmargin1=2, lmargin2=2)
        txt.tag_configure("li", font=(FONT_UI[0], 10), lmargin1=16,
                          lmargin2=24, spacing3=2)
        txt.tag_configure("note", font=(FONT_UI[0], 10, "italic"),
                          foreground="#475569", lmargin1=8, lmargin2=8,
                          spacing1=6, spacing3=6)
        shown = []

        def render(ch):
            txt.configure(state="normal")
            txt.delete("1.0", "end")
            txt.insert("end", ch["title"] + "\n", "h2")
            for kind, text in manual.plain_lines(ch, getattr(self, "lang", "zh")):
                if kind == "h3":
                    txt.insert("end", text + "\n", "h3")
                elif kind == "li":
                    txt.insert("end", text + "\n", "li")
                elif kind == "note":
                    txt.insert("end", text + "\n", "note")
                else:
                    txt.insert("end", text + "\n", "p")
            txt.configure(state="disabled")
            txt.yview_moveto(0)

        def refresh(*_):
            q = qvar.get().strip().lower()
            box.delete(0, "end")
            shown.clear()
            for ch in manual.CHAPTERS:
                hay = (ch["title"] + " " + " ".join(t for _, t in ch["blocks"])).lower()
                if q and q not in hay:
                    continue
                shown.append(ch)
                box.insert("end", ch["title"])
            if shown:
                box.selection_set(0)
                render(shown[0])

        box.bind("<<ListboxSelect>>", lambda e: render(shown[box.curselection()[0]])
                 if box.curselection() else None)
        qvar.trace_add("write", refresh)
        refresh()
        ttk.Button(left, text=self.T("关闭"), command=win.destroy).pack(fill="x", pady=(8, 0))

    def _about(self):
        messagebox.showinfo(
            self.T("关于"),
            f"LanShare {APP_VERSION}\n\n© 2026 Chengling\n\n"
            f"{self.T('局域网共享')} · WebDAV · HTTPS")

    # ================= 检查更新 =================
    def _check_update(self):
        url = (getattr(self.cfg, "update_url", "") or "").strip()
        if not url:
            messagebox.showinfo(
                self.T("检查更新"),
                self.T("未配置更新地址。请在 server_config.json 里设置 "
                       "update_url，指向版本清单 JSON。"))
            return
        self._log(f"[系统] {self.T('正在检查更新…')}")
        threading.Thread(target=self._check_update_bg, args=(url,),
                         daemon=True).start()

    def _check_update_bg(self, url):
        try:
            manifest = updater.fetch_manifest(url)
        except Exception as exc:                   # noqa: BLE001
            self.after(0, lambda e=exc: messagebox.showerror(
                self.T("检查更新"), self.T("检查更新失败：") + str(e)))
            return
        self.after(0, lambda m=manifest: self._update_found(m))

    def _update_found(self, manifest):
        remote = str(manifest.get("version") or "")
        self._update_manifest = manifest
        if not updater.is_newer(remote, APP_VERSION):
            messagebox.showinfo(
                self.T("检查更新"),
                self.T("已是最新版本：") + APP_VERSION)
            return
        notes = str(manifest.get("notes") or "").strip()
        msg = f"{self.T('发现新版本')} {remote}\n\n"
        msg += (notes[:600] + "\n\n") if notes else ""
        msg += self.T("现在下载并更新吗？")
        if not messagebox.askyesno(self.T("检查更新"), msg):
            return
        if not updater.is_frozen():
            webbrowser.open(str(manifest.get("url") or ""))
            return
        self._log(f"[系统] {self.T('正在下载更新…')} {remote}")
        threading.Thread(target=self._install_update_bg,
                         args=(manifest,), daemon=True).start()

    def _install_update_bg(self, manifest):
        try:
            bat = updater.apply_update(sys.executable, manifest,
                                       updater.workdir())
        except Exception as exc:                   # noqa: BLE001
            self.after(0, lambda e=exc: messagebox.showerror(
                self.T("更新失败"), str(e)))
            return

        def done():
            messagebox.showinfo(
                self.T("检查更新"),
                self.T("更新已下载，程序将退出并自动替换，随后重新启动。"))
            try:
                updater.launch_bat(bat)
            except Exception as exc:               # noqa: BLE001
                messagebox.showerror(self.T("更新失败"), str(exc))
                return
            self.after(600, self._quit)
        self.after(0, done)

    # ================= 拖拽 =================
    def _bind_dnd(self):
        if not HAS_DND:
            return
        try:
            self.TkdndVersion = TkinterDnD._require(self)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", self._on_drop)
            self._dnd_ready = True
            self._log(f"[系统] {self.T('已启用拖拽上传')}")
        except Exception as e:
            self._log(f"[提示] {self.T('拖拽上传不可用')}: {e}")

    def _on_drop(self, event):
        try:
            paths = list(self.tk.splitlist(event.data))
        except Exception:
            paths = [str(event.data)]
        self._upload_paths(paths)

    def _upload_paths(self, paths):
        dest = self.cfg.share_dir
        if not os.path.isdir(dest):
            messagebox.showerror(self.T("目录不存在"), dest)
            return
        ok = 0
        for src in paths:
            try:
                name = os.path.basename(src.rstrip("/\\"))
                target = os.path.join(dest, name)
                stem, ext = os.path.splitext(name)
                n = 1
                while os.path.exists(target):
                    target = os.path.join(dest, f"{stem}_{n}{ext}")
                    n += 1
                if os.path.isdir(src):
                    shutil.copytree(src, target)
                else:
                    shutil.copy2(src, target)
                ok += 1
            except OSError as e:
                self._log(f"[警告] {e}")
        self._log(f"[系统] {self.T('已放入')} {ok} {self.T('个文件')}")


def _mb(n):
    n = float(n or 0)
    if n >= 1024 ** 3:
        return "%.1f GB" % (n / 1024 ** 3)
    if n >= 1024 ** 2:
        return "%.1f MB" % (n / 1024 ** 2)
    if n >= 1024:
        return "%.0f KB" % (n / 1024)
    return "%d B" % n


def run():
    app = LanShareApp()
    app.mainloop()
