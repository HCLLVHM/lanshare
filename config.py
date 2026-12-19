"""配置、持久化。密码/用户已迁移到 users.db。"""
import json
import os
from dataclasses import asdict, dataclass, field

DEFAULT_PORT = 8765
from paths import data_path

CONFIG_FILE = data_path("server_config.json")
USER_DB_FILE = data_path("users.db")
SHARE_FILE = data_path("shares.json")


@dataclass
class Config:
    share_dir: str = field(default_factory=lambda: data_path("share"))
    port: int = DEFAULT_PORT
    readonly: bool = False
    show_hidden: bool = False
    max_upload_mb: int = 4096
    upload_parallel: int = 3            # 分片并发数（1-6）
    device_name: str = ""               # 服务器设备名（网页端显示）
    max_connections_per_ip: int = 16
    rate_limit_mbps: int = 0            # 白天限速
    rate_night_mbps: int = 0            # 夜间限速（0 = 与白天相同）
    rate_night_start: str = "23:00"
    rate_night_end: str = "08:00"
    session_ttl_minutes: int = 120
    remember_ttl_days: int = 7
    audit_enabled: bool = True
    audit_reads: bool = False
    audit_hmac_key: str = ""            # 审计导出 HMAC 密钥（空 = 未配置）
    ldap_enabled: bool = False
    ldap_url: str = ""
    ldap_base_dn: str = ""
    ldap_bind_dn: str = ""
    ldap_bind_password: str = ""
    ldap_user_filter: str = "(sAMAccountName={user})"
    ldap_attr_username: str = "sAMAccountName"
    ldap_attr_display: str = "displayName"
    ldap_start_tls: bool = False
    ldap_timeout: int = 5
    auto_start: bool = False
    enable_thumbnails: bool = True
    enable_fulltext: bool = False
    fulltext_max_file_mb: int = 2
    theme: str = "dark"                 # "light" / "dark"
    language: str = "zh"                # zh / en / vi
    cleanup_interval_minutes: int = 60
    backup_interval_hours: int = 0     # 0 = 关闭定时备份
    backup_dir: str = ""              # 留空 = 程序目录/backups
    backup_keep: int = 7
    update_url: str = "https://assets.labdrop.top/apps/lanshare/latest.json"  # 版本清单 JSON；留空 = 不检查更新
    upload_tmp_ttl_hours: int = 24
    zip_tmp_ttl_hours: int = 1
    # mDNS
    use_mdns: bool = True
    mdns_hostname: str = "lanshare"
    prefer_alias: bool = False          # 旧字段，保留兼容
    public_host: str = ""               # 对外域名，例如 lanshare.lan
    lan_ip: str = ""                    # 手动指定本机 IP（多网卡时用）
    adguard_url: str = ""               # AdGuard Home 根地址
    adguard_user: str = ""
    adguard_password: str = ""
    adguard_domain: str = ""            # AG DNS 重写域名
    adguard_auto: bool = False          # 启动时自动同步 AG
    require_login: bool = True          # 关掉后访客可浏览/下载（只读）
    lan_only: bool = True
    discovery_enabled: bool = True   # UDP 广播，便于同网段发现
    device_approval: bool = False
    webdav_enabled: bool = True         # /dav/ WebDAV 服务
    tls_enabled: bool = False           # HTTPS（需要证书）
    tls_cert: str = ""                  # PEM 证书路径
    tls_key: str = ""                   # PEM 私钥路径
    # 共享挂载：[{alias, path, mode}]，mode = rw / ro / drop
    mounts: list = field(default_factory=list)
    # 回收站
    temp_dir: str = ""                  # 缓存目录；留空 = 程序目录下 tmp/
    trash_days: int = 30
    trash_max_mb: int = 5120
    # 进入桌面程序的 PIN（PBKDF2 哈希，只锁本机界面）
    app_pin_hash: str = ""
    pin_enabled: bool = True
    admin_confirm_enabled: bool = True
    idle_lock_min: int = 10
    # 兼容旧字段
    password_hash: str = ""

    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        changed = False
        if not os.path.exists(CONFIG_FILE):
            # 首次运行：默认共享目录放在程序目录下，并建出来
            try:
                os.makedirs(cfg.share_dir, exist_ok=True)
            except OSError:
                pass
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError):
                data = {}
            if isinstance(data, dict):
                data.pop("password", None)  # 清除旧明文
                for k, v in data.items():
                    if hasattr(cfg, k):
                        setattr(cfg, k, v)
        # 旧配置：只有 share_dir，没有 mounts
        if not isinstance(cfg.mounts, list) or not cfg.mounts:
            cfg.mounts = [{"alias": "", "path": cfg.share_dir, "mode": "rw"}]
            changed = True
        if not cfg.mounts[0].get("alias", "") and cfg.mounts:
            cfg.share_dir = cfg.mounts[0].get("path") or cfg.share_dir
        # 默认主机名.local（旧的 lanshare 自动升级，避免同网段冲突）
        if not cfg.mdns_hostname or cfg.mdns_hostname == "lanshare":
            from mounts import hostname_alias
            cfg.mdns_hostname = hostname_alias()
            changed = True
        if cfg.language not in ("zh", "en", "vi"):
            cfg.language = "zh"
        try:
            cfg.port = int(cfg.port)
        except (TypeError, ValueError):
            cfg.port = DEFAULT_PORT
        if changed:
            cfg.save()
        return cfg

    def save(self) -> bool:
        tmp = CONFIG_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, ensure_ascii=False, indent=2)
            os.replace(tmp, CONFIG_FILE)
            return True
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False

    def as_snapshot(self) -> dict:
        """给前端/CLI 展示用的配置快照（不含密码类字段）。"""
        return {k: v for k, v in asdict(self).items() if k != "password_hash"}
