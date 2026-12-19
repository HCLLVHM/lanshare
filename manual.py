"""程序内使用说明书：桌面端与网页共用同一份内容。"""
from __future__ import annotations

from html import escape

from i18n import tr
from templates import SHARED_CSS

try:
    from manual_i18n import EN, VI
except Exception:
    EN, VI = {}, {}

_TRANSLATIONS = {"en": EN, "vi": VI}


def _T(text: str, lang: str) -> str:
    if lang in _TRANSLATIONS:
        return _TRANSLATIONS[lang].get(text, text)
    return text

CHAPTERS = [
    {
        "id": "start", "title": "快速开始",
        "blocks": [
            ("h3", "第一次启动"),
            ("p", "打开 LanShare 后，点“启动服务”，状态灯变绿。打开浏览器访问程序里显示的地址，手机、平板、其他电脑都可以。"),
            ("p", "本机点“打开浏览器”会自动免登录；其他设备需要输入账号密码。管理员账号在首次运行时设置。"),
            ("h3", "三个常用动作"),
            ("li", "上传文件：点“上传文件”，或把文件拖到页面任意位置。"),
            ("li", "上传文件夹：点“上传文件夹”，选择整个目录，空目录也会保留。"),
            ("li", "分享：文件右键 → 分享文件，可设密码、有效期，生成二维码海报。"),
            ("note", "如果按钮没反应，先刷新页面；仍然不行，确认服务已启动、端口没有被其他程序占用。"),
        ],
    },
    {
        "id": "sharing", "title": "共享目录与模式",
        "blocks": [
            ("h3", "共享位置"),
            ("p", "“概览”里可以添加多个共享目录，每个目录有一个别名。访问时用“别名/子目录”区分，例如 share/项目A。"),
            ("li", "别名留空表示默认共享，直接访问根路径。"),
            ("li", "有多个共享位置时，访问根路径先出现选择页；默认位置也有自己的卡片，点开即可进入。"),
            ("li", "只有第一个共享位置可以留空别名；其他位置必须填写唯一的别名，否则只能访问其中一个。"),
            ("li", "别名只能使用字母、数字、短横线和下划线。"),
            ("h3", "三种模式"),
            ("li", "读写：可浏览、上传、改名、删除。"),
            ("li", "只读：只能浏览和下载。"),
            ("li", "投递箱：只显示上传页，不能浏览或下载已有文件，适合收作业、收报表。"),
            ("p", "每个共享目录可单独指定“可读用户/可写用户”，从现有账号中多选；两边都留空表示所有账号都可用（仍受角色限制）。"),
            ("note", "删除、改名、分享等写操作仍受账号角色限制；只读账号在读写目录里也不能写。"),
        ],
    },
    {
        "id": "accounts", "title": "账户与角色",
        "blocks": [
            ("h3", "三种角色"),
            ("li", "只读（viewer）：浏览、下载、分享，不能上传或删除。"),
            ("li", "可读写（editor）：浏览、上传、改名、删除、分享。"),
            ("li", "管理员（admin）：全部权限，包括成员、设备准入、审计、设置、备份。"),
            ("h3", "账户操作"),
            ("p", "“成员”页可以添加账号、改角色、改名、重置密码、设置配额。零配额表示不限容量。"),
            ("p", "登录后点右上角用户名可以修改自己的密码。管理员不能把自己降级，避免把自己锁在外面。"),
            ("note", "关闭“需要登录”后，访客默认只读；在页面右上角登录后即可按角色上传和管理。"),
        ],
    },
    {
        "id": "twofa", "title": "两步验证（2FA）",
        "blocks": [
            ("h3", "启用两步验证"),
            ("p", "管理员登录后，在「成员」页底部找到「我的两步验证」，生成密钥；用 Google Authenticator / Microsoft Authenticator 扫码或手动输入密钥，再输入 6 位动态码启用。"),
            ("li", "启用后，每次登录该账号除密码外还要输入 30 秒动态码；只影响这个账号。"),
            ("li", "动态码错误会记入审计；连续失败仍受登录限速保护，不会泄露密码是否正确。"),
            ("p", "停用：在同一卡片输入当前动态码后点“停用”。密钥只保存在本机 users.db，不上传云端。"),
            ("note", "如果手机丢失，管理员可在另一台已登录设备上停用该账号的两步验证，或用备份恢复 users.db。"),
        ],
    },
    {
        "id": "upload", "title": "上传与下载",
        "blocks": [
            ("h3", "大文件"),
            ("p", "超过 5MB 的文件自动分片、并发上传，支持断点续传。中断后重新选择同名文件，会从已完成的分片继续。"),
            ("p", "上传面板会显示每个文件的状态、已传大小和百分比；失败的文件可以单条重试，也可以“全部重试”。"),
            ("h3", "文件夹与压缩包"),
            ("p", "“上传文件夹”会保留子目录结构；拖拽目录也可以。压缩包可以用“上传并解压”，解压后原 zip 自动删除。"),
            ("h3", "下载"),
            ("p", "文件行右侧的下载按钮直接下载；图片、视频、音频、PDF 支持在线预览。大文件下载支持断点与 Range。"),
            ("note", "上传中刷新会被拦截；关闭页面前请等上传完成，或保留队列下次继续。"),
        ],
    },
    {
        "id": "share", "title": "分享与请求箱",
        "blocks": [
            ("h3", "分享链接"),
            ("p", "右键文件 → 分享文件，可设置访问密码、有效期、下载次数。一次性链接下载一次后失效。"),
            ("p", "还可单独限制“查看次数”：打开分享页或目录算一次查看，真正下载文件再算一次下载；任一额度用完，链接立即失效。"),
            ("p", "复制和二维码始终使用局域网地址（mDNS 名或本机 IP），不会生成 127.0.0.1 的本机链接。"),
            ("p", "“分享管理”里可以搜索、分页、复制、打开、下载二维码海报、批量改密码、删除。"),
            ("h3", "二维码海报"),
            ("p", "海报包含文件名、二维码、访问地址、密码和有效期，适合发到群里或打印。"),
            ("h3", "文件请求箱"),
            ("p", "管理员在“文件请求箱”生成一个只允许上传的链接。对方无需账号，只能向指定目录投递文件，不能浏览或下载其他内容。"),
            ("li", "可设标题、有效期（0 表示永久）、单文件大小上限。"),
            ("li", "可随时复制链接或删除；上传记录会计入审计。"),
        ],
    },
    {
        "id": "nearby", "title": "附近设备与设备准入",
        "blocks": [
            ("h3", "附近设备"),
            ("p", "顶栏雷达图标会扫描同一局域网内运行 LanShare 的设备，显示设备名、地址、版本。双方需在同一网段，并放行 UDP 37021。"),
            ("p", "扫描过的设备会保留在“最近设备”，离线后仍可复制地址；清除记录仅管理员可操作。"),
            ("p", "不同网段或交换机隔离了多播时，可在雷达面板底部点“手动添加设备”，填 http://IP:端口（端口默认 8765）即可；手动设备同样会进入最近设备。"),
            ("h3", "设备准入"),
            ("p", "默认关闭，优先使用账号密码登录。开启后，新设备首次登录会进入待批准状态，管理员在“设备准入”里批准或拒绝。"),
            ("note", "管理员自己的设备始终放行；设备准入不替代密码，只是额外一道门。"),
        ],
    },
    {
        "id": "trash", "title": "回收站与审计",
        "blocks": [
            ("h3", "回收站"),
            ("p", "删除的文件先进入回收站，默认保留 30 天或最多 5GB，超限自动清理。普通用户只能看到自己删除的文件，管理员可以看全部。"),
            ("p", "回收站支持恢复、彻底删除、按设备筛选。恢复时若重名会自动加 _1 后缀。"),
            ("h3", "审计与日志"),
            ("p", "审计记录登录、上传、下载、删除、改名、分享、设置等操作；桌面端与后台都按最新在上显示，并支持分页。"),
            ("p", "服务日志保留最近 800 行，最新在上；可一键清空显示，不影响磁盘上的审计文件。"),
        ],
    },
    {
        "id": "settings", "title": "设置与备份",
        "blocks": [
            ("h3", "常用设置"),
            ("li", "端口、单文件上限、每 IP 连接数、上传并发分片。"),
            ("li", "白天/夜间限速与夜间时段；0 表示不限速。"),
            ("li", "只读模式、显示隐藏文件、图片缩略图、全文搜索、审计、HTTPS、mDNS。"),
            ("li", "WebDAV：工具栏或「工具 → WebDAV 配置…」打开开关与地址；Windows 资源管理器可映射为网络驱动器。"),
            ("li", "本机设备名称：会显示在网页顶栏、页脚和版本信息里。"),
            ("h3", "服务器模式（无界面）"),
            ("p", "命令行加 --server 可只跑服务、不显示窗口，适合把 LanShare 单独放在一台机器上做文件服务器。"),
            ("p", "用 --data-dir 指定配置、共享、回收站和日志目录，--log-file 指定日志文件；例如 LanShare.exe --server --data-dir D:\\LanShareData --log-file D:\\LanShareData\\server.log --port 8765。"),
            ("note", "服务器模式没有托盘和主界面；停止用 Ctrl+C（控制台）或任务管理器，日常管理用浏览器后台。"),
            ("h3", "备份"),
            ("p", "“工具 → 从备份还原…”可选择之前导出的 zip，还原配置、账号和分享链接；还原前会自动保留 .before-restore 快照，完成后程序重启。"),
            ("p", "可设置备份目录（支持 NAS/SMB 的 UNC 路径）、间隔小时和保留份数；也可以“备份配置”手动导出 zip。"),
            ("p", "备份包含配置、账号库、分享、回收站索引、审计等数据，不包含共享目录里的文件。"),
            ("h3", "进入 PIN 与退出"),
            ("li", "「工具 → 设置进入 PIN…」可设置 4 位以上 PIN；下次打开桌面程序需要输入。"),
            ("li", "PIN 只锁本机界面，不替代账号密码；忘记 PIN 可删除配置里的 app_pin_hash 或恢复备份。"),
            ("li", "停止服务不要管理员密码；退出托盘默认要管理员密码，可在设置关闭「退出/托盘需管理员验证」。"),
            ("li", "从托盘打开控制台只验证进入 PIN，不再要求管理员密码；设置可关闭 PIN。"),
    ("li", "设置里取消「进入 PIN」或「退出/托盘需管理员」并保存后立即生效；之后进入/退出不再验证。"),
            ("li", "Windows 网络位置里显示 @SSL 是旧命名，实际协议是 TLS；LanShare 界面统一写作 HTTPS / TLS。"),
            ("li", "最小化到托盘会立即锁定；设置「空闲自动锁定（分钟）」可到点自动缩回托盘；Ctrl+Shift+L 立即锁定。"),
            ("li", "「工具 → 网络诊断…」检查端口占用、防火墙、WebClient/WebDAV 配置并给出建议。"),
            ("li", "服务器模式可运行 install-service.bat 注册 Windows 服务，数据/日志在 --data-dir 目录。"),
            ("li", "后台「服务信息」可查看 WebDAV 锁的文件、剩余时间并强制解锁。"),
            ("note", "还原会先停服务、保留 .before-restore 快照；不要手工解压覆盖正在运行的程序目录。"),
        ],
    },
    {
        "id": "network", "title": "局域网访问与安全",
        "blocks": [
            ("h3", "仅允许局域网"),
            ("p", "默认开启：只有本机、私有网段、链路本地和 CGNAT 地址能访问，公网请求返回 403。需要临时放开时可在设置里关闭。"),
            ("h3", "本机免登录"),
            ("p", "在服务器电脑上点“打开浏览器”会生成 120 秒有效的一次性票据，自动以管理员登录；其他设备仍要账号密码。"),
            ("h3", "HTTPS"),
            ("p", "可选，默认关闭。打开「设置」勾选 HTTPS 并保存，程序会自动生成自签证书 certs/server.crt 与 certs/server.key，不需要自己准备证书。"),
            ("p", "开启后地址变为 https，二维码和分享链接会跟着变。浏览器或 Windows 第一次访问会提示证书不受信任，这是自签证书的正常现象。"),
            ("p", "客户端信任证书（不需要管理员）：把 certs/server.crt 拷到客户端，执行 certutil -user -addstore Root server.crt，然后重启浏览器。"),
            ("p", "证书按本机局域网 IP 生成；换 IP 后重新勾选保存一次，让证书包含新 IP。"),
            ("h3", "LDAP / AD 登录（可选）"),
            ("p", "本地账号密码验证失败后，服务器才会尝试 LDAP。需要安装 ldap3，并在 server_config.json 配置 ldap_enabled、ldap_url、ldap_base_dn、ldap_bind_dn、ldap_bind_password、ldap_user_filter。"),
            ("p", "LDAP 首次登录成功会自动建立一个 viewer 本地账号；角色由管理员在成员页调整。未安装 ldap3 时本地登录不受影响。"),
            ("h3", "审计导出签名"),
            ("p", "设置环境变量 LANSHARE_AUDIT_KEY 或配置 audit_hmac_key 后，导出的 CSV 响应头 X-LanShare-Signature 为 HMAC-SHA256 签名；未配置时为空。"),
            ("note", "只在本机/局域网使用；公网访问请走 VPN。不要在公网直接映射端口。"),
        ],
    },
    {
        "id": "webdav", "title": "WebDAV 挂载",
        "blocks": [
            ("h3", "地址"),
            ("p", "在地址后加 /dav/，例如 https://192.168.1.10:8765/dav/。账号密码与网页相同；viewer 只读，editor/admin 可写。"),
            ("h3", "Windows"),
            ("p", "Windows 默认只允许 HTTPS 上的 Basic 认证（BasicAuthLevel=1），HTTP 映射会失败。先在设置里开启 HTTPS，再映射 https://IP:8765/dav/。"),
            ("p", "证书信任：certutil -user -addstore Root server.crt；然后重启浏览器或资源管理器。"),
            ("h3", "单目录与多目录"),
            ("p", "只有一个默认共享目录时，/dav/ 就是该目录，可直接新建、改名、删除；有多个共享目录时，用 /dav/别名/。"),
            ("h3", "手机与 macOS"),
            ("p", "iOS 文件、macOS Finder、Android 文件管理器都可添加 WebDAV 服务器；建议先用浏览器确认账号可登录。"),
            ("note", "WebDAV 走明文 HTTP 时密码可被同网段嗅探；对安全敏感时开启 HTTPS 或只在可信网络使用。"),
            ("p", "如果映射后不能写：确认账号不是 viewer；在 Windows 凭据管理器删除旧凭据，断开网络位置后重连。"),
            ('h3', '大文件'),
            ('p', 'Windows 资源管理器经 WebDAV 复制受 WebClient 的 FileSizeLimitInBytes 限制（默认约 50MB），超过会报 0x800700DF。这是 Windows 客户端限制，不是 LanShare 限制；大文件请用网页上传/下载或 rclone copy，管理员可改注册表后重启 WebClient。'),
        ],
    },
    {
        "id": "faq", "title": "常见问题",
        "blocks": [
            ("h3", "其他电脑打不开"),
            ("li", "确认服务已启动、地址是局域网 IP，不是 127.0.0.1。"),
            ("li", "检查 Windows 防火墙是否放行 TCP 端口（默认 8765）。"),
            ("li", "公司 DNS 可能劫持 .local；优先用 IP 访问，或在“域名与 DNS”里配置 AdGuard/hosts。"),
            ("h3", "本机 IP 变了怎么办"),
            ("li", "服务不用重启；程序顶栏和托盘会显示新的 IP，把新地址告诉同事即可。"),
            ("li", "已发出的旧 IP 链接会失效，这是地址本身变了；重新复制分享链接或二维码即可，分享 token 仍然有效。"),
            ("li", "想避免反复变 IP：给这台电脑在路由器里做 DHCP 地址保留，或设置静态 IP。"),
            ("li", "更省心：在“域名与 DNS”里配置固定域名（如 lanshare.lan），之后分享链接会自动使用这个域名。"),
            ("li", "切换 Wi-Fi 或网线后仍打不开：两台设备必须在同一网段；Windows 可能把新网络当作“公用网络”拦截 8765，请在防火墙里允许 LanShare 或放开对应网络的端口。"),
            ("h3", "上传失败或很慢"),
            ("li", "文件名不能包含 \\ : * ? \" < > |，出现提示时先改名。"),
            ("li", "慢网络把上传并发分片调低到 2；局域网可调到 3-6。"),
            ("li", "大文件中断后重新选择同名文件即可续传。"),
            ("h3", "登录后又变回访客"),
            ("p", "升级到 4.8.1 以上，并在登录后正常跳回首页；若仍异常，清除浏览器缓存再试。"),
        ],
    },
    {
        "id": "security", "title": "安全建议",
        "blocks": [
            ("li", "管理员密码不要用 123456 这类弱密码，定期更换。"),
            ("li", "共享目录尽量按项目拆分，敏感目录用只读或投递箱模式。"),
            ("li", "开启审计，定期查看异常登录、批量删除和陌生设备。"),
            ("li", "不要长期关闭“仅允许局域网”，不要把端口直接映射到公网。"),
            ("li", "设备准入适合人员流动大的环境；开启后及时清理离职设备。"),
            ("li", "配置定时备份到 NAS，至少保留 7 份。"),
        ],
    },
]


def _blocks_html(blocks, lang: str = "zh") -> str:
    out, in_list = [], False
    for kind, text in blocks:
        text = _T(text, lang)
        if kind == "li":
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>%s</li>" % escape(text))
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if kind == "h3":
            out.append("<h3>%s</h3>" % escape(text))
        elif kind == "note":
            out.append('<div class="manual-note">%s</div>' % escape(text))
        else:
            out.append("<p>%s</p>" % escape(text))
    if in_list:
        out.append("</ul>")
    return "".join(out)


MANUAL_CSS = """
.manual-page{background:var(--bg);color:var(--text)}
.manual-top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:12px;
padding:12px max(18px,calc(50vw - 660px));background:color-mix(in srgb,var(--card) 88%,transparent);
border-bottom:1px solid var(--border);backdrop-filter:blur(14px)}
.manual-brand{display:flex;align-items:center;gap:9px;font-weight:700;text-decoration:none;color:var(--text)}
.manual-brand img{width:30px;height:30px;border-radius:9px}
.manual-back{color:var(--muted);text-decoration:none;font-size:13px}
.manual-back:hover{color:var(--primary)}
.manual-wrap{display:grid;grid-template-columns:250px minmax(0,1fr);gap:26px;
max-width:1320px;margin:24px auto 60px;padding:0 22px}
.manual-nav{position:sticky;top:78px;align-self:start;background:var(--card);border:1px solid var(--border);
border-radius:16px;padding:14px;max-height:calc(100vh - 110px);overflow:auto}
.manual-search{width:100%;height:36px;margin-bottom:10px;border:1px solid var(--border);
border-radius:10px;padding:0 10px;background:var(--bg);color:var(--text);font-size:13px}
.manual-nav a{display:block;padding:7px 9px;border-radius:8px;color:var(--muted);
text-decoration:none;font-size:13px;margin-bottom:2px}
.manual-nav a:hover{background:color-mix(in srgb,var(--primary) 9%,transparent);color:var(--primary)}
.manual-body section{background:var(--card);border:1px solid var(--border);border-radius:18px;
padding:26px 30px;margin-bottom:18px;scroll-margin-top:84px}
.manual-body h2{font-size:22px;margin-bottom:14px}
.manual-body h3{font-size:15px;margin:20px 0 8px}
.manual-body p,.manual-body li{font-size:14px;line-height:1.85;color:var(--text)}
.manual-body ul{padding-left:20px;margin:6px 0 10px}
.manual-note{margin:12px 0;padding:10px 13px;border-radius:10px;font-size:13px;line-height:1.7;
background:color-mix(in srgb,var(--primary) 7%,transparent);border-left:3px solid var(--primary)}
.manual-hint{font-size:12px;color:var(--muted);margin-top:8px}
@media (max-width:820px){
.manual-wrap{grid-template-columns:1fr;padding:0 14px}
.manual-nav{position:static;max-height:none;order:2}.manual-body{order:1}
.manual-top{flex-wrap:wrap;gap:8px;padding:9px 12px}
.manual-brand{font-size:15px;white-space:nowrap}
.manual-brand img{width:26px;height:26px}
.manual-back{white-space:nowrap;font-size:12px}
.manual-top .btn{height:34px;padding:0 9px;font-size:12px}
.manual-top .langsel{max-width:96px}
.manual-hint{display:none}
}
@media (max-width:480px){
.manual-back{font-size:0}
.manual-back::before{content:"←";font-size:15px}
.manual-top{row-gap:6px}
}
@media print{.manual-top,.manual-nav{display:none}.manual-wrap{display:block;padding:0}
.manual-body section{break-inside:avoid;border:0;box-shadow:none;padding:0 0 18px}}
"""

MANUAL_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%%TITLE%% · LanShare</title>
<link rel="icon" href="/favicon.ico" sizes="any">
<style>%%SHARED_CSS%%""" + MANUAL_CSS + """</style>
</head>
<body class="manual-page">
<header class="manual-top">
  <a class="manual-brand" href="/"><img src="/__icon__/180" alt="">LanShare</a>
  <a class="manual-back" href="/">← %%BACK%%</a>
  <div style="margin-left:auto;display:flex;align-items:center;gap:10px">
    %%LANGSEL%%
    <button class="btn btn-ghost" id="manualTheme" title="%%THEME%%" onclick="manualTheme()">◐</button>
    <button class="btn btn-ghost" onclick="window.print()">%%PRINT%%</button>
  </div>
</header>
<div class="manual-wrap">
  <aside class="manual-nav">
    <input class="manual-search" id="manualSearch" placeholder="%%SEARCH%%" oninput="manualFilter(this.value)">
    <nav id="manualNav">
%%NAV%%
    </nav>
    <div class="manual-hint">%%TIP%%</div>
  </aside>
  <main class="manual-body" id="manualBody">
%%BODY%%
  </main>
</div>
<script>
(function(){var t=localStorage.getItem('lanshare_theme');if(t)document.documentElement.dataset.theme=t;})();
function manualTheme(){
  var d=document.documentElement;
  var t=(d.dataset.theme==='dark')?'light':'dark';
  d.dataset.theme=t; localStorage.setItem('lanshare_theme',t);
}
function manualFilter(q){
  q=(q||"").trim().toLowerCase();
  var secs=document.querySelectorAll("#manualBody section");
  var links=document.querySelectorAll("#manualNav a");
  secs.forEach(function(s,i){
    var hit=!q||s.textContent.toLowerCase().indexOf(q)>=0;
    s.style.display=hit?"":"none";
    if(links[i]) links[i].style.display=hit?"":"none";
  });
}
</script>
</body>
</html>
"""


def render_manual(lang: str = "zh") -> str:
    nav, body = [], []
    for ch in CHAPTERS:
        nav.append('<a href="#%s">%s</a>' % (ch["id"], escape(_T(ch["title"], lang))))
        body.append('<section id="%s"><h2>%s</h2>%s</section>'
                    % (ch["id"], escape(_T(ch["title"], lang)), _blocks_html(ch["blocks"], lang)))
    html = (MANUAL_HTML.replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%NAV%%", "".join(nav))
            .replace("%%BODY%%", "".join(body))
            .replace("%%BACK%%", tr("返回文件", lang))
            .replace("%%PRINT%%", tr("打印 / 保存 PDF", lang))
            .replace("%%SEARCH%%", tr("搜索说明书…", lang))
            .replace("%%TIP%%", tr("说明书随版本更新；找不到答案时看“常见问题”。", lang))
            .replace("%%THEME%%", tr("切换浅色/深色", lang))
            .replace("%%TITLE%%", tr("使用说明书", lang)))
    return html


def plain_lines(chapter: dict, lang: str = "zh") -> list[tuple[str, str]]:
    """给桌面端 Text 控件用的纯文本块。"""
    out = []
    tip = {"zh": "提示：", "en": "Tip: ", "vi": "Gợi ý: "}.get(lang, "Tip: ")
    for kind, text in chapter["blocks"]:
        text = _T(text, lang)
        if kind == "li":
            out.append(("li", "• " + text))
        elif kind == "h3":
            out.append(("h3", text))
        elif kind == "note":
            out.append(("note", tip + text))
        else:
            out.append(("p", text))
    return out
