"""HTML 模板。"""
import json
import urllib.parse
from html import escape

from i18n import tr
from utils import icon_svg

SHARED_CSS = """:root,[data-theme="light"]{
--bg:#f5f6fa;--bg-subtle:#eef0f6;--card:#ffffff;--text:#14161c;--muted:#5c6272;
--subtle:#959bab;--border:#e7e9f0;--border-2:#d6d9e4;
--primary:#4f46e5;--primary-h:#4338ca;--primary-soft:#eef1ff;
--danger:#e11d48;--danger-soft:#ffeaef;--success:#0f9f6e;--warning:#c77d00;
--radius:18px;--radius-sm:11px;
--shadow-sm:0 1px 2px rgba(16,24,40,.05);
--shadow-md:0 10px 28px -14px rgba(16,24,40,.22);
--shadow-lg:0 24px 60px -24px rgba(16,24,40,.35);
--ring:0 0 0 3px color-mix(in srgb,var(--primary) 16%,transparent);
--c-folder:#d97706;--c-folder-s:#fff4dd;--c-image:#0f9488;--c-image-s:#dcfbf5;
--c-video:#db2777;--c-video-s:#fdeaf3;--c-audio:#7c3aed;--c-audio-s:#f1ebff;
--c-archive:#ea580c;--c-archive-s:#ffefe2;--c-code:#4f46e5;--c-code-s:#eef1ff;
--c-doc:#2563eb;--c-doc-s:#e8f1ff;--c-pdf:#dc2626;--c-pdf-s:#ffe9e9;
--c-text:#52596b;--c-text-s:#f1f3f8;--c-file:#6b7280;--c-file-s:#f1f3f8;
}
[data-theme="dark"]{
--bg:#08090d;--bg-subtle:#12141b;--card:#0f1117;--text:#f5f6fa;--muted:#9aa1b2;
--subtle:#6b7280;--border:#22252f;--border-2:#333846;
--primary:#8b93ff;--primary-h:#a5a9ff;--primary-soft:#1c1e3a;
--danger:#fb7185;--danger-soft:#3b0a19;--success:#34d399;--warning:#fbbf24;
--shadow-sm:0 1px 2px rgba(0,0,0,.5);
--shadow-md:0 12px 32px -14px rgba(0,0,0,.8);
--shadow-lg:0 28px 70px -28px rgba(0,0,0,.9);
--ring:0 0 0 3px color-mix(in srgb,var(--primary) 22%,transparent);
--c-folder:#fbbf24;--c-folder-s:#2c1f06;--c-image:#2dd4bf;--c-image-s:#062a28;
--c-video:#f472b6;--c-video-s:#360a20;--c-audio:#a78bfa;--c-audio-s:#241344;
--c-archive:#fb923c;--c-archive-s:#31160a;--c-code:#a5b4fc;--c-code-s:#1b1e3c;
--c-doc:#7cb3ff;--c-doc-s:#101f38;--c-pdf:#f87171;--c-pdf-s:#340e0e;
--c-text:#a7aec0;--c-text-s:#1a1d26;--c-file:#8b93a5;--c-file-s:#1a1d26;
}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%}
body{overflow-x:hidden;font-family:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",
"Hiragino Sans GB","Microsoft YaHei","Noto Sans SC",sans-serif;
background:
radial-gradient(1100px 520px at 8% -12%,color-mix(in srgb,var(--primary) 9%,transparent),transparent 62%),
radial-gradient(900px 460px at 108% 4%,color-mix(in srgb,var(--c-image) 7%,transparent),transparent 58%),
var(--bg);
background-attachment:fixed;color:var(--text);font-size:14.5px;line-height:1.55;
-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
::selection{background:color-mix(in srgb,var(--primary) 22%,transparent)}
a{color:var(--primary);text-decoration:none}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;
padding:0 15px;height:38px;border-radius:var(--radius-sm);
border:1px solid var(--border);background:var(--card);color:var(--text);
font-size:13.5px;font-weight:600;cursor:pointer;transition:transform .12s,background .15s,
border-color .15s,box-shadow .15s;font-family:inherit;box-shadow:var(--shadow-sm);
white-space:nowrap}
.btn:hover{background:var(--bg-subtle);border-color:var(--border-2);
transform:translateY(-1px);box-shadow:var(--shadow-md)}
.btn:active{transform:translateY(0);box-shadow:var(--shadow-sm)}
.btn-primary{background:linear-gradient(135deg,#6366f1,var(--primary));
border-color:transparent;color:#fff;
box-shadow:0 8px 20px -10px color-mix(in srgb,var(--primary) 75%,transparent)}
.btn-primary:hover{background:linear-gradient(135deg,#7376ff,var(--primary-h));
border-color:transparent}
.btn-xs{height:26px;padding:0 9px;font-size:11.5px;border-radius:7px}
.quota-cell{white-space:nowrap;font-size:12.5px;color:var(--muted)}
.btn-danger{background:var(--danger);border-color:var(--danger);color:#fff}
.btn-danger:hover{background:color-mix(in srgb,var(--danger) 88%,#000);
border-color:transparent}
.btn-ghost{background:transparent;border-color:transparent;box-shadow:none;color:var(--muted)}
.btn-ghost:hover{background:var(--bg-subtle);color:var(--text);box-shadow:none}
.btn svg{flex-shrink:0}
input[type=text],input[type=password],input[type=number],input[type=search],select,textarea{
width:100%;height:40px;padding:0 12px;background:var(--card);border:1px solid var(--border);
border-radius:var(--radius-sm);font-size:14px;color:var(--text);outline:none;
font-family:inherit;transition:border-color .15s,box-shadow .15s,background .15s}
input::placeholder{color:var(--subtle)}
input:focus,select:focus,textarea:focus{border-color:var(--primary);box-shadow:var(--ring)}
textarea{height:auto;min-height:92px;padding:10px 12px;resize:vertical;line-height:1.5}
select{cursor:pointer;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' fill='none' stroke='%2394a3b8' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
background-position:calc(100% - 12px) center;background-size:14px 14px;background-repeat:no-repeat;padding-right:32px}
.trash-tools{display:flex;gap:8px;align-items:center;margin-bottom:10px;color:var(--muted);font-size:13px}
.trash-tools select{width:auto;min-width:130px;height:34px}
.trash-row{display:flex;align-items:center;gap:12px;padding:12px 4px;
  border-bottom:1px solid var(--border)}

.nearby-row{display:flex;align-items:center;gap:12px;padding:10px 2px;border-bottom:1px solid var(--border)}
.nearby-main{flex:1;min-width:0}
.nearby-name{font-weight:600;font-size:13.5px;color:var(--text)}
.nearby-addr{font-size:12px;color:var(--muted);margin-top:2px;word-break:break-all}
.nearby-self{font-size:10.5px;color:var(--primary);border:1px solid color-mix(in srgb,var(--primary) 35%,transparent);border-radius:999px;padding:1px 6px;margin-left:6px}
.nearby-acts{display:flex;gap:6px;flex:none}
.nearby-off{opacity:.72}
.nearby-when{font-size:11.5px;color:var(--muted);margin-top:2px}
.nearby-note{font-size:12px;color:var(--muted);margin:10px 0 4px}
@media(max-width:768px){.nearby-acts .btn{padding:0 8px}}
.share-tools{display:flex;gap:10px;align-items:center;margin-bottom:12px;flex-wrap:wrap}
.share-chk{display:flex;align-items:center;margin-right:2px}
.share-chk input{width:15px;height:15px;accent-color:var(--primary)}
.share-tools input{flex:1;height:38px;border-radius:10px;border:1px solid var(--border);
background:var(--bg);color:var(--text);padding:0 12px;font-size:13px;box-sizing:border-box}
#shareCount{color:var(--muted);font-size:12px;white-space:nowrap}
.share-pager{display:flex;gap:10px;align-items:center;justify-content:flex-end;
margin-top:12px;color:var(--muted);font-size:12px}
.share-row{display:flex;align-items:center;gap:12px;padding:12px 4px;
  border-bottom:1px solid var(--border)}
.share-row:last-child{border-bottom:0}
.share-main{flex:1;min-width:0}
.share-name{font-weight:600;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.share-meta{color:var(--muted);font-size:12px;margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.share-acts{display:flex;gap:6px;flex-shrink:0}
.trash-row:last-child{border-bottom:0}
.trash-main{flex:1;min-width:0}
.trash-name{display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trash-meta{display:block;color:var(--muted);font-size:12px;margin-top:3px}
.trash-acts{display:flex;gap:6px;flex-shrink:0}
.toast{position:fixed;bottom:26px;left:50%;transform:translate(-50%,90px);
background:var(--text);color:var(--bg);padding:11px 20px;border-radius:12px;
font-size:13.5px;font-weight:600;box-shadow:var(--shadow-lg);opacity:0;
transition:all .3s cubic-bezier(.34,1.4,.64,1);z-index:200;pointer-events:none;
max-width:calc(100vw - 32px)}
.toast.show{transform:translate(-50%,0);opacity:1}
.toast.success{background:var(--success);color:#fff}
.toast.error{background:var(--danger);color:#fff}
.drop-overlay{position:fixed;inset:0;z-index:150;display:flex;align-items:center;
justify-content:center;background:color-mix(in srgb,var(--bg) 72%,transparent);
backdrop-filter:blur(8px);pointer-events:none}
.drop-overlay[hidden]{display:none}
.drop-overlay-card{display:flex;flex-direction:column;align-items:center;gap:10px;
padding:44px 58px;border:2px dashed var(--primary);border-radius:26px;
background:var(--card);box-shadow:var(--shadow-lg);color:var(--primary);
text-align:center;animation:pop .18s ease-out}
.drop-overlay-card b{font-size:20px;color:var(--text);letter-spacing:-.01em}
.drop-overlay-card span{font-size:13px;color:var(--muted)}
@keyframes pop{from{transform:scale(.96);opacity:0}to{transform:scale(1);opacity:1}}
@keyframes rowin{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
@keyframes stripes{from{background-position:0 0}to{background-position:36px 0}}
.up-card{margin-top:12px;padding:12px 14px;border:1px solid var(--border);
border-radius:14px;background:var(--card);box-shadow:var(--shadow-sm)}
.up-bar{height:8px;background:var(--bg-subtle);border-radius:999px;
overflow:hidden;margin-top:8px}
.up-fill{height:100%;border-radius:999px;background:
linear-gradient(90deg,var(--primary),#8b5cf6);background-size:36px 100%;
animation:stripes 1s linear infinite;transition:width .25s}
.up-files{max-height:190px;overflow:auto;margin-top:10px;border-top:1px dashed var(--border);padding-top:8px}
.up-more{font-size:11.5px;color:var(--muted);padding:6px 2px}
.up-file{display:flex;align-items:center;gap:8px;padding:4px 2px;font-size:12px;
color:var(--muted);border-radius:6px}
.up-file.up{color:var(--text);background:var(--primary-soft)}
.up-file.fail{color:var(--danger)}
.up-ic{width:14px;text-align:center;font-weight:700}
.up-name{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.up-meta{font-variant-numeric:tabular-nums;white-space:nowrap}
.mountbar{display:flex;gap:8px;flex-wrap:wrap;padding:2px 0 12px}
.mountbar .chip{text-decoration:none;display:inline-flex;align-items:center}
.mbadge{margin-left:6px;font-size:10.5px;padding:1px 6px;border-radius:6px;
background:var(--primary-soft);color:var(--primary);font-weight:700}
.mount-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));
gap:16px;padding:10px 0}
.mount-card{display:block;text-align:left;background:var(--card);border:1px solid var(--border);
border-radius:var(--radius);padding:20px;color:var(--text);text-decoration:none;
transition:all .18s;box-shadow:var(--shadow-sm)}
.mount-card:hover{border-color:color-mix(in srgb,var(--primary) 50%,var(--border));
transform:translateY(-2px);box-shadow:var(--shadow-md)}
.mount-card .m-name{font-size:16px;font-weight:700;display:flex;align-items:center;gap:8px}
.mount-card .m-path{margin-top:6px;font-family:ui-monospace,Consolas,monospace;font-size:11.5px;
color:var(--muted);word-break:break-all}
.mount-card .m-meta{margin-top:8px;font-size:12px;color:var(--subtle)}
.trash-row{display:flex;align-items:center;gap:10px;padding:11px 0;
border-bottom:1px solid color-mix(in srgb,var(--border) 70%,transparent)}
.trash-row:last-child{border-bottom:none}
.trash-row .grow{flex:1;min-width:0;word-break:break-all}
.trash-row .meta{font-size:12px;color:var(--muted);margin-top:2px}
.langsel{background:var(--card);color:var(--text);border:1px solid var(--border);
border-radius:10px;padding:0 26px 0 10px;height:34px;font-size:12.5px;font-family:inherit;
box-shadow:var(--shadow-sm);cursor:pointer;width:auto;flex:0 0 auto;max-width:150px}
.langsel-float{position:fixed;top:16px;right:18px;z-index:300}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);
box-shadow:var(--shadow-sm)}
.panel .card{padding:20px}
table{width:100%;border-collapse:separate;border-spacing:0}
th{font-weight:700;color:var(--muted);font-size:11.5px;letter-spacing:.06em;
text-transform:uppercase;background:color-mix(in srgb,var(--bg-subtle) 80%,transparent);
padding:11px 14px;position:sticky;top:0;z-index:2;text-align:left}
td{padding:11px 14px;border-bottom:1px solid color-mix(in srgb,var(--border) 65%,transparent)}
tbody tr:hover td{background:color-mix(in srgb,var(--primary) 4%,transparent)}
tr:last-child td{border-bottom:none}
.auth-card{background:var(--card);border-radius:24px;box-shadow:var(--shadow-lg);
border:1px solid var(--border)}
.view-toggle{position:fixed;right:20px;bottom:20px;z-index:60;width:44px;height:44px;
border-radius:14px;border:1px solid var(--border);background:var(--card);
color:var(--text);box-shadow:var(--shadow-md);cursor:pointer;font-size:16px;
display:inline-flex;align-items:center;justify-content:center;transition:all .15s}
.view-toggle:hover{border-color:var(--primary);color:var(--primary);transform:translateY(-1px)}
.preview-video{max-width:100%;max-height:70vh;border-radius:12px;background:#000}
.preview-audio{width:100%;margin:20px 0}
#lightbox{position:fixed;inset:0;z-index:200;background:rgba(3,5,10,.82);
backdrop-filter:blur(4px);display:none;align-items:center;justify-content:center;cursor:zoom-out}
#lightbox.on{display:flex}
#lightbox img{max-width:94vw;max-height:92vh;border-radius:14px;
box-shadow:0 30px 90px rgba(0,0,0,.6)}
#liveBox{position:fixed;left:18px;bottom:18px;z-index:55;width:272px;
max-height:240px;overflow:auto;background:color-mix(in srgb,var(--card) 88%,transparent);
backdrop-filter:blur(14px);border:1px solid var(--border);
border-radius:16px;box-shadow:var(--shadow-md);padding:12px 14px;font-size:12px}
#liveBox .live-title{font-weight:700;margin-bottom:8px;display:flex;
align-items:center;gap:7px;color:var(--muted);font-size:12px}
#liveBox .live-title::before{content:"";width:7px;height:7px;border-radius:50%;
background:var(--success);box-shadow:0 0 0 3px color-mix(in srgb,var(--success) 18%,transparent)}
#liveBox .ev{padding:5px 0;border-bottom:1px dashed color-mix(in srgb,var(--border) 80%,transparent);
word-break:break-all;color:var(--muted)}
#liveBox .ev:last-child{border-bottom:none}
#liveBox .ev b{font-weight:600;color:var(--text)}
#liveBox .ev-time{float:right;font-size:10.5px;color:var(--muted);opacity:.8}
#liveBox .live-badge{background:var(--primary);color:#fff;border-radius:999px;
padding:1px 6px;font-size:10px;cursor:pointer}
#liveBox.live-off{opacity:.72}
#liveBox.live-off .live-title::before{background:var(--muted);box-shadow:none}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--text) 20%,transparent);
border-radius:999px;border:2px solid transparent;background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:color-mix(in srgb,var(--text) 34%,transparent);
background-clip:content-box;border:2px solid transparent}
@media (max-width:640px){#liveBox{display:none}}
.brand .logo,.topbar .logo,.auth-brand .logo,.auth-mobile-brand .logo{
background:url("/__icon__/180") center/cover no-repeat !important;
color:transparent !important;font-size:0 !important}
.brand .logo svg,.topbar .logo svg{display:none}"""

AUTH_CSS = """
.auth-shell{display:grid;grid-template-columns:1.05fr .95fr;min-height:100vh}
.auth-brand{position:relative;overflow:hidden;padding:56px 52px;
display:flex;flex-direction:column;justify-content:space-between;color:#fff;
background:linear-gradient(145deg,#312e81 0%,#4f46e5 48%,#7c3aed 100%)}
.auth-brand::before,.auth-brand::after{content:"";position:absolute;
border-radius:50%;filter:blur(2px);pointer-events:none}
.auth-brand::before{width:420px;height:420px;right:-160px;top:-150px;
background:radial-gradient(circle,rgba(255,255,255,.22),transparent 65%)}
.auth-brand::after{width:520px;height:520px;left:-220px;bottom:-260px;
background:radial-gradient(circle,rgba(129,140,248,.35),transparent 62%)}
.auth-brand-top{position:relative;z-index:1;display:flex;align-items:center;gap:12px}
.auth-brand .logo{width:42px;height:42px;border-radius:13px;
background:url("/__icon__/180") center/cover no-repeat;
display:grid;place-items:center;font-weight:800;font-size:0;color:transparent;
border:1px solid rgba(255,255,255,.20);box-shadow:0 6px 18px rgba(15,23,42,.28)}
.auth-brand .name{font-size:19px;font-weight:650;letter-spacing:-.01em}
.auth-brand .name span{display:block;font-size:11.5px;font-weight:400;
opacity:.72;letter-spacing:.04em;margin-top:2px}
.auth-hero{position:relative;z-index:1;margin:46px 0 auto;max-width:430px}
.auth-hero h2{font-size:clamp(26px,2.6vw,34px);line-height:1.22;
letter-spacing:-.02em;margin-bottom:14px;font-weight:650}
.auth-hero p{font-size:14px;line-height:1.75;color:rgba(255,255,255,.76);
max-width:390px}
.auth-points{position:relative;z-index:1;display:flex;flex-wrap:wrap;
gap:10px;margin-top:26px}
.auth-point{display:flex;align-items:center;gap:8px;font-size:12.5px;
padding:8px 13px;border-radius:999px;background:rgba(255,255,255,.12);
border:1px solid rgba(255,255,255,.18);color:rgba(255,255,255,.92)}
.auth-point b{font-weight:600}
.auth-copy{position:relative;z-index:1;font-size:12px;color:rgba(255,255,255,.55)}
.auth-panel{display:flex;align-items:center;justify-content:center;
padding:40px 28px;background:var(--bg);position:relative}
.auth-card{width:100%;max-width:372px;padding:34px 34px 24px;box-sizing:border-box}
.auth-wrap{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:28px 16px;box-sizing:border-box}
.auth-mobile-brand{display:none;align-items:center;gap:10px;font-weight:800;font-size:17px;letter-spacing:-.02em;margin-bottom:22px}
.auth-mobile-brand .logo{width:38px;height:38px;border-radius:11px;flex-shrink:0;background:url("/__icon__/180") center/cover no-repeat;box-shadow:0 6px 16px rgba(15,23,42,.18)}
.auth-eyebrow{font-size:12px;font-weight:600;letter-spacing:.09em;
text-transform:uppercase;color:var(--primary);margin-bottom:12px}
.auth-card h1{font-size:25px;letter-spacing:-.02em;margin-bottom:7px}
.auth-card .sub{color:var(--muted);font-size:13.5px;margin-bottom:28px}
.auth-note{background:rgba(16,185,129,.10);color:#0f9d6e;border-radius:10px;padding:8px 10px;font-size:12.5px;margin:-12px 0 16px}
.auth-hint{margin-top:14px;color:var(--muted);font-size:11.5px;line-height:1.5;text-align:center}
.auth-card .field{margin-bottom:12px}
.auth-card .field label{display:block;font-size:12.5px;font-weight:500;
color:var(--muted);margin-bottom:7px}
.auth-card input[type=text],.auth-card input[type=password]{
height:46px;border-radius:12px}
.auth-card button{width:100%;height:46px;margin-top:18px;border:0;
border-radius:12px;background:linear-gradient(135deg,var(--primary),var(--primary-h));
color:#fff;font:inherit;font-size:14.5px;font-weight:600;cursor:pointer;
transition:filter .15s,transform .15s;box-shadow:0 10px 24px rgba(79,70,229,.22)}
.auth-card button:hover{filter:brightness(1.06);transform:translateY(-1px)}
.auth-card .err{color:var(--danger);font-size:13px;text-align:center;
margin-top:12px;min-height:18px}
.auth-foot{margin-top:26px;padding-top:18px;border-top:1px solid var(--border);
display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted)}
.remember{display:flex;align-items:center;gap:8px;font-size:13px;
color:var(--muted);margin-top:12px}
.remember input{width:auto;accent-color:var(--primary)}
@media (max-width:860px){
  .auth-shell{grid-template-columns:1fr}
  .auth-brand{display:none}
  .auth-mobile-brand{display:flex}
  .auth-eyebrow{display:none}
  .auth-panel{min-height:100vh;padding:32px 22px}
}
"""


def _render_item(item, base_url, readonly, thumbs_on, can_share,
                 guest=False, share_token=""):
    name_raw = item["name"]
    name_attr = escape(name_raw, quote=True)
    encoded_name = urllib.parse.quote(name_raw)
    url = base_url + encoded_name + ("/" if item["is_dir"] else "")
    display = escape(name_raw) + ("/" if item["is_dir"] else "")
    cat = item["category"]
    rel_full = (item["rel_path"] + "/" if item["rel_path"] else "") + name_raw

    thumb_html = ""
    if thumbs_on and cat == "image":
        thumb_url = "/__thumb__/" + urllib.parse.quote(rel_full)
        if share_token:
            thumb_url += "?s=" + urllib.parse.quote(share_token)
        thumb_html = (f'<span class="file-thumb"><img loading="lazy" '
                      f'src="{thumb_url}" alt="" '
                      f'onload="this.classList.add(\'loaded\')"></span>')

    actions = []
    if item["is_dir"]:
        actions.append(f'<a class="act" href="{url}" title="打开">'
                       f'{icon_svg("folder", 16)}</a>')
        if not guest:
            actions.append(f'<a class="act" href="/__zip__/{urllib.parse.quote(rel_full)}" '
                           f'title="打包下载">{icon_svg("archive", 16)}</a>')
    else:
        actions.append(f'<a class="act" href="{url}" download title="下载">'
                       f'{icon_svg("file", 16)}</a>')
        if not guest:
            actions.append(f'<button class="act" data-act="preview" '
                           f'data-preview="{urllib.parse.quote(rel_full)}" title="预览">'
                           f'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" '
                           f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                           f'stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>'
                           f'<circle cx="12" cy="12" r="3"/></svg></button>')
    if can_share and not guest:
        actions.append(f'<button class="act" data-act="share" '
                       f'data-share="{urllib.parse.quote(rel_full)}" title="分享">'
                       f'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" '
                       f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                       f'stroke-linejoin="round"><circle cx="18" cy="5" r="3"/>'
                       f'<circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/>'
                       f'<path d="m8.59 13.51 6.83 3.98M15.41 6.51l-6.82 3.98"/></svg></button>')
    if not readonly:
        actions.append(f'<button class="act" data-act="rename" data-name="{name_attr}" '
                       f'title="重命名">'
                       f'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" '
                       f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                       f'stroke-linejoin="round"><path d="M12 20h9"/>'
                       f'<path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/></svg></button>')
        actions.append(f'<button class="act danger" data-act="delete" data-name="{name_attr}" '
                       f'title="删除">'
                       f'<svg viewBox="0 0 24 24" width="16" height="16" fill="none" '
                       f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                       f'stroke-linejoin="round"><path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
                       f'<path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg></button>')

    cls = "file-row" + (" is-dir" if item["is_dir"] else "")
    preview_attr = "" if (item["is_dir"] or guest) else \
        f' data-preview="{urllib.parse.quote(rel_full)}"'
    meta = item.get("meta") or {}
    extra = ""
    tags = [str(t) for t in (meta.get("tags") or [])][:4]
    chips = "".join(f'<span class="tag">{escape(t)}</span>' for t in tags)
    note = meta.get("note") or ""
    if note:
        chips += (f'<span class="note-dot" title="{escape(note, quote=True)}">'
                  '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" '
                  'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                  'stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5'
                  'a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg></span>')
    if chips:
        extra = f'<span class="name-extra">{chips}</span>'
    return f"""<li class="{cls}" data-name="{name_attr}" data-size="{item['size']}" data-time="{item['raw_mtime']}" data-cat="{cat}"{(' data-tags="' + escape(','.join(tags), quote=True) + '"') if tags else ''}>
  <span class="col-check"><input type="checkbox" class="row-select"></span>
  <a class="col-name" href="{url}"{preview_attr}>
    {thumb_html}<span class="file-icon" data-cat="{cat}">{icon_svg(cat, 18)}</span>
    <span class="name">{display}</span>{extra}
  </a>
  <span class="col-size">{item['size_str']}</span>
  <span class="col-time">{item['mtime']}</span>
  <span class="col-actions">{''.join(actions)}</span>
</li>"""


INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="%%THEME%%">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#4f46e5">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/favicon.ico" sizes="any">
<title>%%TITLE%%</title>
<style>
%%SHARED_CSS%%
#connBanner{position:fixed;left:50%;top:74px;transform:translateX(-50%);
  z-index:9999;display:none;align-items:center;gap:8px;padding:9px 16px;
  border-radius:999px;background:#b91c1c;color:#fff;font-size:13px;
  box-shadow:0 8px 24px rgba(0,0,0,.22)}
#connBanner.show{display:flex}
#connBanner[hidden]{display:none!important}
#connBanner .dot{width:8px;height:8px;border-radius:50%;background:#fecaca;
  animation:connpulse 1.2s infinite}
@keyframes connpulse{50%{opacity:.3}}
@media (max-width:820px){#connBanner{top:112px;font-size:12px;padding:8px 12px;max-width:calc(100vw - 24px)}}
.container{max-width:1200px;margin:0 auto;padding:0 22px 88px}
.topbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:12px;
width:100vw;padding:13px max(22px,calc(50vw - 578px));
margin:0 0 4px calc(50% - 50vw);
background:color-mix(in srgb,var(--card) 78%,transparent);
backdrop-filter:saturate(1.6) blur(18px);-webkit-backdrop-filter:saturate(1.6) blur(18px);
border-bottom:1px solid color-mix(in srgb,var(--border) 75%,transparent)}
.topbar a.icon-btn{width:auto;flex:0 0 auto;padding:0 10px;white-space:nowrap;font-size:12.5px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:16.5px;
letter-spacing:-.02em;flex-shrink:0}
.brand .logo,.auth-brand .logo,.topbar .logo{background:url("/__icon__/180") center/cover no-repeat;color:transparent;font-size:0;overflow:hidden;box-shadow:0 4px 12px rgba(15,23,42,.18)}
.brand .logo svg,.auth-brand .logo svg,.topbar .logo svg{display:none}
.brand .logo{width:34px;height:34px;border-radius:11px;flex-shrink:0;
background:linear-gradient(140deg,#6d6ffa,#4f46e5 60%,#4338ca);
display:flex;align-items:center;justify-content:center;color:#fff;
box-shadow:0 6px 16px -8px rgba(79,70,229,.75),inset 0 1px 0 rgba(255,255,255,.25)}
.brand-text{white-space:nowrap}
.brand-chip.server-chip{background:var(--primary-soft);color:var(--primary);
border-color:transparent;max-width:120px}
.brand-chip{max-width:170px;overflow:hidden;text-overflow:ellipsis;
white-space:nowrap;font-size:11.5px;font-weight:600;color:var(--muted);
background:var(--bg-subtle);border:1px solid var(--border);border-radius:7px;padding:2px 8px}
.search-wrap{flex:1 1 auto;min-width:200px;max-width:520px;display:flex;gap:8px}
.search-input-wrap{position:relative;flex:1;min-width:0}
.search-input-wrap svg{position:absolute;left:14px;top:50%;transform:translateY(-50%);
color:var(--subtle);pointer-events:none}
.search-input-wrap input{padding-left:42px;border-radius:999px;background:var(--card)}
.search-mode{width:auto;flex:0 0 auto;max-width:132px;border-radius:999px;font-size:12.5px;
height:40px;padding-left:14px}
.icon-btn{width:36px;height:36px;flex-shrink:0;display:inline-flex;align-items:center;
justify-content:center;background:transparent;border:1px solid transparent;border-radius:10px;
color:var(--muted);cursor:pointer;transition:all .15s}
.icon-btn:hover{background:var(--bg-subtle);border-color:var(--border);color:var(--text)}
.user-chip{display:inline-flex;align-items:center;gap:7px;height:34px;padding:0 11px 0 5px;
border-radius:999px;background:var(--bg-subtle);border:1px solid var(--border);
font-size:12.5px;color:var(--muted);flex-shrink:0}
.device-chip{display:inline-flex;align-items:center;gap:5px;height:32px;
padding:0 11px;border-radius:999px;background:var(--soft);border:1px solid var(--border);
color:var(--muted);font-size:11.5px;font-weight:500;cursor:pointer;max-width:132px;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:all .15s}
.device-chip:hover{color:var(--primary);border-color:var(--primary);background:var(--card)}
.user-chip .avatar{width:24px;height:24px;border-radius:50%;
background:linear-gradient(135deg,#6366f1,var(--primary));
display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:800}
.user-chip .user-name{max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.breadcrumbs{padding:18px 2px 6px;font-size:13px;color:var(--muted);
display:flex;align-items:center;gap:3px;flex-wrap:wrap}
.breadcrumbs a{padding:3px 8px;border-radius:8px;color:var(--muted);font-weight:500;
transition:all .12s}
.breadcrumbs a:hover{background:var(--bg-subtle);color:var(--text)}
.breadcrumbs .sep{color:var(--subtle);opacity:.7}
.breadcrumbs .current{color:var(--text);font-weight:700;padding:3px 6px}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;
gap:12px;padding:10px 0 12px}
.toolbar-left{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.toolbar-right{display:flex;gap:8px;align-items:center;color:var(--muted);font-size:12.5px;
font-weight:500;letter-spacing:.01em}
.chips{display:flex;gap:6px;flex-wrap:wrap;padding-bottom:14px}
.chip{padding:0 13px;height:30px;border-radius:999px;background:var(--bg-subtle);
border:1px solid transparent;font-size:12.5px;color:var(--muted);cursor:pointer;
transition:all .15s;font-family:inherit;font-weight:500;display:inline-flex;
align-items:center;gap:5px}
.chip:hover{background:var(--border);color:var(--text)}
.chip.active{background:var(--primary-soft);border-color:color-mix(in srgb,var(--primary) 45%,transparent);
color:var(--primary);font-weight:700}
.dropzone{margin:0 0 16px;padding:16px 20px;text-align:left;display:flex;
flex-wrap:wrap;align-items:center;gap:6px 14px;
background:linear-gradient(135deg,color-mix(in srgb,var(--primary) 5%,var(--card)),var(--card));
border:1.5px dashed color-mix(in srgb,var(--primary) 30%,var(--border));
border-radius:16px;cursor:pointer;transition:all .18s}
.dropzone:hover,.dropzone.dragover{border-color:var(--primary);background:
color-mix(in srgb,var(--primary) 7%,var(--card));box-shadow:var(--ring)}
.dropzone .dz-icon{width:38px;height:38px;border-radius:12px;display:flex;
align-items:center;justify-content:center;flex-shrink:0;
background:var(--primary-soft);color:var(--primary)}
.dropzone .dz-icon svg{width:19px;height:19px}
.dropzone .dz-title{font-size:14px;font-weight:700;margin:0}
.dropzone .dz-hint{font-size:12.5px;color:var(--muted)}
.dropzone .dz-hint a{font-weight:600}
#progress{margin:0;font-size:12.5px;color:var(--primary);font-weight:600;
min-height:0;flex-basis:100%}
#progress:empty{display:none}
.dropzone > div:last-child{margin-left:auto}
.list-wrap{background:var(--card);border:1px solid var(--border);
border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow-sm)}
.list-header{background:var(--bg-subtle);border-bottom:1px solid var(--border);
  display:grid;grid-template-columns:40px minmax(0,1fr) 96px 150px 164px;
  align-items:center;gap:10px;padding:0 18px}
.guest-banner{background:rgba(79,70,229,.09);border:1px solid rgba(79,70,229,.22);
  color:var(--text);border-radius:12px;padding:10px 14px;font-size:13px;
  margin:10px 0 0;display:flex;align-items:center;gap:6px}
.guest-banner a{color:var(--primary);font-weight:600}
.guest-banner[hidden]{display:none}
.file-row{display:grid;
grid-template-columns:40px minmax(0,1fr) 96px 150px 164px;
align-items:center;gap:10px;padding:0 18px}
.list-header{height:44px;font-size:11px;font-weight:700;color:var(--subtle);
text-transform:uppercase;letter-spacing:.07em;background:var(--bg-subtle);
border-bottom:1px solid var(--border);position:sticky;top:0;z-index:6;
backdrop-filter:blur(12px)}
.list-header>span{user-select:none}
.list-header .sortable{cursor:pointer;display:inline-flex;align-items:center;gap:4px}
.list-header .sortable:hover{color:var(--primary)}
.list-header .col-size,.list-header .col-time{text-align:right}
.file-row{height:58px;border-bottom:1px solid color-mix(in srgb,var(--border) 62%,transparent);
transition:background .12s,box-shadow .12s;content-visibility:auto;
contain-intrinsic-size:58px;position:relative;animation:rowin .18s ease-out both}
.file-row:last-child{border-bottom:none}
.file-row:hover{background:color-mix(in srgb,var(--primary) 5%,var(--card));
box-shadow:inset 3px 0 0 color-mix(in srgb,var(--primary) 65%,transparent)}
.file-row.selected{background:var(--primary-soft);box-shadow:inset 3px 0 0 var(--primary)}
.col-check{display:flex;align-items:center;justify-content:center}
.col-check input{width:16px;height:16px;cursor:pointer;accent-color:var(--primary)}
.col-name{display:flex;align-items:center;gap:11px;color:var(--text);
font-size:14.5px;font-weight:600;min-width:0}
.col-name .name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.name-extra{display:flex;align-items:center;gap:4px;flex:0 1 auto;min-width:0;overflow:hidden}
.tag{font-size:10.5px;line-height:1;padding:4px 7px;border-radius:999px;
color:var(--primary);background:var(--primary-soft);white-space:nowrap;
border:1px solid color-mix(in srgb,var(--primary) 18%,transparent)}
.note-dot{display:inline-flex;align-items:center;color:var(--muted);opacity:.75}
.file-row:hover .note-dot{opacity:1}
@media (max-width:768px){
#themeBtn{display:none}.name-extra{display:none}}
.col-name:hover .name{color:var(--primary)}
.file-icon{width:36px;height:36px;border-radius:11px;display:inline-flex;
align-items:center;justify-content:center;flex-shrink:0;background:var(--c-file-s);
color:var(--c-file)}
.file-icon[data-cat="folder"]{background:var(--c-folder-s);color:var(--c-folder)}
.file-icon[data-cat="image"]{background:var(--c-image-s);color:var(--c-image)}
.file-icon[data-cat="video"]{background:var(--c-video-s);color:var(--c-video)}
.file-icon[data-cat="audio"]{background:var(--c-audio-s);color:var(--c-audio)}
.file-icon[data-cat="archive"]{background:var(--c-archive-s);color:var(--c-archive)}
.file-icon[data-cat="code"]{background:var(--c-code-s);color:var(--c-code)}
.file-icon[data-cat="doc"]{background:var(--c-doc-s);color:var(--c-doc)}
.file-icon[data-cat="pdf"]{background:var(--c-pdf-s);color:var(--c-pdf)}
.file-icon[data-cat="text"]{background:var(--c-text-s);color:var(--c-text)}
.file-thumb{width:36px;height:36px;border-radius:11px;overflow:hidden;flex-shrink:0;
border:1px solid var(--border);background:linear-gradient(90deg,var(--bg-subtle) 0%,
var(--border) 50%,var(--bg-subtle) 100%);background-size:200% 100%;
animation:skeleton 1.5s infinite}
.file-thumb img{width:100%;height:100%;object-fit:cover;display:block;opacity:0;transition:opacity .2s}
.file-thumb img.loaded{opacity:1}
@keyframes skeleton{0%{background-position:200% 0}100%{background-position:-200% 0}}
.col-size,.col-time{color:var(--muted);font-size:12.5px;font-variant-numeric:tabular-nums;
text-align:right;white-space:nowrap;font-weight:500}
.col-actions{display:flex;justify-content:flex-end;gap:2px;opacity:.85;
transition:opacity .15s}
.file-row:hover .col-actions,.file-row.selected .col-actions{opacity:1}
.act{width:30px;height:30px;display:inline-flex;align-items:center;justify-content:center;
background:transparent;border:none;cursor:pointer;color:var(--subtle);border-radius:8px;
transition:all .12s;padding:0}
.act:hover{background:var(--bg-subtle);color:var(--text)}
.act.danger:hover{background:var(--danger-soft);color:var(--danger)}
.empty{padding:80px 24px;text-align:center;color:var(--muted)}
.empty .empty-icon{width:68px;height:68px;margin:0 auto 16px;border-radius:20px;
background:linear-gradient(140deg,var(--primary-soft),var(--bg-subtle));
display:flex;align-items:center;justify-content:center;color:var(--primary)}
.empty .empty-title{font-size:15.5px;font-weight:700;color:var(--text);margin-bottom:5px}
.empty .empty-hint{font-size:13px;margin-bottom:16px}
.batch-bar{position:fixed;left:50%;bottom:26px;visibility:hidden;opacity:0;
transform:translate(-50%,calc(100% + 48px));
display:flex;align-items:center;gap:10px;padding:9px 10px 9px 18px;
background:color-mix(in srgb,var(--text) 94%,transparent);color:var(--bg);
border-radius:16px;box-shadow:var(--shadow-lg);transition:transform .26s cubic-bezier(.34,1.4,.64,1);
z-index:50;max-width:calc(100vw - 32px);backdrop-filter:blur(8px)}
.batch-bar.show{visibility:visible;opacity:1;transform:translate(-50%,0)}
.batch-bar .count{font-weight:700;font-size:13px;white-space:nowrap}
.batch-btn{padding:0 12px;height:32px;border-radius:9px;border:none;font-size:12.5px;
font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:5px;
background:rgba(255,255,255,.16);color:inherit;font-family:inherit;transition:all .15s}
[data-theme="dark"] .batch-btn{background:rgba(0,0,0,.22)}
.batch-btn:hover{background:rgba(255,255,255,.26)}
[data-theme="dark"] .batch-btn:hover{background:rgba(0,0,0,.36)}
.batch-btn.danger{background:var(--danger);color:#fff}
.modal{position:fixed;inset:0;z-index:100;background:rgba(8,10,16,.5);
backdrop-filter:blur(6px);display:none;align-items:center;justify-content:center;
padding:20px;animation:fadeIn .18s ease}
.modal.show{display:flex}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
.modal-card{background:var(--card);border-radius:20px;width:100%;max-width:470px;
max-height:90vh;box-shadow:var(--shadow-lg);overflow:hidden;display:flex;
flex-direction:column;border:1px solid var(--border);
animation:slideUp .22s cubic-bezier(.34,1.4,.64,1)}
@keyframes slideUp{from{transform:translateY(24px) scale(.98);opacity:0}
to{transform:translateY(0) scale(1);opacity:1}}
.modal-card.wide{max-width:min(900px,92vw)}
.modal-header{padding:17px 20px;border-bottom:1px solid var(--border);
display:flex;align-items:center;justify-content:space-between;gap:10px}
.modal-title{font-size:15.5px;font-weight:700}
.modal-body{padding:20px;overflow-y:auto}
.modal-footer{padding:13px 20px;border-top:1px solid var(--border);
display:flex;justify-content:flex-end;gap:8px;background:var(--bg-subtle)}
.field-row{display:flex;flex-direction:column;gap:6px;margin-bottom:14px}
.field-row label{font-size:12.5px;color:var(--muted);font-weight:600}
.field-inline{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.preview-frame{width:100%;height:70vh;border:none;background:var(--bg-subtle);border-radius:12px}
.preview-img-wrap{width:100%;text-align:center;background:var(--bg-subtle);
border-radius:12px;padding:12px}
.preview-img-wrap img{max-width:100%;max-height:68vh;border-radius:8px;display:inline-block}
.share-result{margin-top:12px;padding:12px;background:var(--bg-subtle);
border-radius:10px;word-break:break-all;font-size:13px;color:var(--muted);
border:1px solid var(--border)}
.ctx-menu{position:fixed;z-index:70;min-width:176px;padding:6px;margin:0;list-style:none;
background:color-mix(in srgb,var(--card) 96%,transparent);border:1px solid var(--border);
border-radius:12px;box-shadow:var(--shadow-lg);backdrop-filter:blur(12px)}
.ctx-item{display:flex;gap:9px;align-items:center;width:100%;padding:8px 10px;border:0;
background:none;color:var(--text);font:inherit;font-size:13px;border-radius:8px;
cursor:pointer;text-align:left}
.ctx-item:hover{background:var(--bg-subtle)}
.ctx-item.danger{color:var(--danger)}
.ctx-sep{height:1px;margin:5px 6px;background:var(--border)}
.prop-list{display:grid;grid-template-columns:84px 1fr;gap:9px 12px;font-size:13px;padding:2px 0}
.prop-list dt{color:var(--muted)}
.prop-list dd{margin:0;word-break:break-all}
.data-note{font-size:12px;color:var(--subtle);margin-top:8px}
body.grid-view #fileList{display:grid;grid-template-columns:repeat(auto-fill,minmax(184px,1fr));
gap:14px;padding:14px}
body.grid-view .file-row{display:flex;flex-direction:column;align-items:flex-start;
gap:8px;height:auto;padding:14px;border:1px solid var(--border);border-radius:14px;
background:var(--card);box-shadow:var(--shadow-sm);content-visibility:auto}
body.grid-view .file-row:hover{transform:translateY(-2px);box-shadow:var(--shadow-md);
box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--primary) 30%,transparent),
0 14px 30px -18px rgba(0,0,0,.35)}
body.grid-view .col-check{position:absolute;top:10px;right:10px;opacity:0;transition:opacity .15s}
body.grid-view .file-row:hover .col-check{opacity:1}
body.grid-view .col-size,body.grid-view .col-time,body.grid-view .col-actions{display:none}
body.grid-view .col-name{flex-direction:column;align-items:flex-start;gap:8px;width:100%}
body.grid-view .file-icon,body.grid-view .file-thumb{width:100%;height:92px;border-radius:10px}
body.grid-view .file-icon svg{width:30px;height:30px}
body.grid-view .name{white-space:normal;word-break:break-all;font-size:12.5px;
font-weight:600;line-height:1.4;max-height:2.8em;overflow:hidden}
@media (max-width:900px){
.list-header,.file-row{grid-template-columns:40px minmax(0,1fr) 90px 140px}
.col-time{display:none}
.list-header .col-time{display:none}
}
@media (max-width:768px){
.container{padding:0 14px 88px}
.toolbar{flex-wrap:nowrap}
.toolbar-left{flex-wrap:nowrap;overflow-x:auto;max-width:100%;scrollbar-width:none;padding-bottom:2px}
.toolbar-left::-webkit-scrollbar{display:none}
.toolbar-left .btn{flex:0 0 auto}
.col-actions .act[data-act="preview"],.col-actions .act[data-act="rename"]{display:none}
.col-name .name{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;
-webkit-box-orient:vertical;overflow:hidden;line-height:1.35}
.topbar{width:auto;padding:11px 14px;margin:0 -14px 4px;flex-wrap:wrap;
row-gap:9px;gap:7px}
.topbar > .brand{order:0}
.topbar > .device-chip{display:none}
.topbar > .user-chip{order:1;padding:0 4px}
.topbar > .langsel{order:2;max-width:96px;font-size:11.5px}
.topbar > a.icon-btn{order:3;width:auto;padding:0 9px;font-size:12.5px}
.topbar > a.icon-btn,.topbar .icon-btn{white-space:nowrap}
.topbar > #themeBtn{order:4}
.brand .brand-chip{display:none}
.search-wrap{order:9;flex:1 1 100%;max-width:none}
.user-chip .user-name{display:none}
.list-header{display:none}
.list-wrap{border-radius:16px}
.file-row{grid-template-columns:32px minmax(0,1fr) auto;height:auto;
padding:12px 14px;gap:4px 10px;align-items:center}
.file-row .col-size{display:block;grid-row:2;grid-column:2;text-align:left;
font-size:11.5px;color:var(--subtle);font-weight:500}
.file-row .col-time{display:none}
.file-icon,.file-thumb{width:40px;height:40px;border-radius:11px}
.col-name{grid-column:2;grid-row:1}
.col-actions{grid-column:3;grid-row:1/3;opacity:1}
.col-check{grid-column:1;grid-row:1/3}
.chips{width:100%;overflow-x:auto;flex-wrap:nowrap;padding-bottom:12px;scrollbar-width:none}
.chips::-webkit-scrollbar{display:none}
.chip{flex-shrink:0}
.search-mode{display:none}
.toolbar-right{display:none}
.dropzone{padding:14px}
.dropzone > div:last-child{margin-left:0}
.batch-bar{bottom:16px;left:14px;right:14px;transform:translateY(140%)}
.batch-bar.show{transform:translateY(0)}
body.grid-view #fileList{grid-template-columns:repeat(auto-fill,minmax(132px,1fr));gap:10px;padding:10px}
body.grid-view .file-icon,body.grid-view .file-thumb{height:76px}
}
@media (max-width:520px){
.topbar{gap:6px}
.topbar .brand-text{display:none}
.topbar > .langsel{max-width:80px}
.view-toggle{display:none}
.toolbar-left .btn{padding:0 12px;font-size:13px}
}
</style>
</head>
<body data-user="%%USERNAME%%" data-device="%%DEVICE_NAME%%"
      data-parallel="%%UPLOAD_PARALLEL%%">
<div id="connBanner" hidden role="status" aria-live="polite"><span class="dot"></span><span>网络已断开，正在重连…</span></div>
<div class="container">
  <header class="topbar">
    <div class="brand">
      <span class="logo">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
             stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>
        </svg>
      </span>
      <span class="brand-text">LanShare</span>
      <span class="brand-chip server-chip" title="服务器设备">%%SERVER_DEVICE%%</span>
    </div>
    <div class="search-wrap">
      <div class="search-input-wrap">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none"
             stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>
        </svg>
        <input id="searchInput" type="text" placeholder="搜索..." autocomplete="off">
      </div>
      <select id="searchMode" class="search-mode">
        <option value="name">名称</option>
        <option value="all">全盘文件名</option>
        <option value="content">内容</option>
      </select>
    </div>
    <div class="user-chip" title="账户与密码"%%USERCHIP_EXTRA%%>
      <span class="avatar">%%USER_INITIAL%%</span>
      <span class="user-name">%%USERNAME%%</span>
    </div>
    %%DEVICECHIP%%
    %%LANGSEL%%
  %%AUTHLINK%%
  %%NEARBY%%
  %%SHAREMGR%%
  %%ADMINLINK%%
  <a class="icon-btn" href="/manual" target="_blank" title="使用说明书" aria-label="使用说明书">
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
         stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/>
      <path d="M4 5.5v16M8 7h8M8 11h6"/>
    </svg>
  </a>
  <button class="icon-btn" id="trashBtn" title="回收站" onclick="openMyTrash()">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
           stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/>
      </svg>
    </button>
  <button class="icon-btn" id="themeBtn" title="切换主题">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
           stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>
      </svg>
    </button>
  </header>

  <div class="guest-banner"%%GUEST_HIDDEN%%>
    访客只读模式 · <a href="/login">登录后可上传和管理</a>
  </div>
  <nav class="breadcrumbs">%%BREADCRUMBS%%</nav>
  %%MOUNTBAR%%
  <div class="toolbar">
    <div class="toolbar-left">%%TOOLBAR%%</div>
    <div class="toolbar-right" id="totalInfo">%%TOTAL%%</div>
  </div>
  <div class="chips">%%CHIPS%%</div>

%%DROPZONE%%

  <div class="list-wrap">
    <div class="list-header">
      <span class="col-check"><input type="checkbox" id="selectAll" title="全选"></span>
      <span class="sortable" data-sort="name">名称</span>
      <span class="sortable col-size" data-sort="size">大小</span>
      <span class="sortable col-time" data-sort="time">修改时间</span>
      <span></span>
    </div>
    <ul class="file-list" id="fileList">%%FILE_ITEMS%%</ul>
    %%EMPTY%%
    %%MORE%%
  </div>
</div>

<div class="batch-bar" id="batchBar"%%BATCH_HIDDEN%%>
  <span class="count"><span id="batchCount">0</span> 项已选</span>
  <button class="batch-btn" id="batchZip">打包下载</button>
  %%BATCH_MOVE%%%%BATCH_DELETE%%
  <button class="batch-btn" id="batchClear">取消</button>
</div>


<ul class="ctx-menu" id="ctxMenu" hidden></ul>
<div class="modal" id="modal">
  <div class="modal-card" id="modalCard">
    <div class="modal-header">
      <div class="modal-title" id="modalTitle"></div>
      <button class="icon-btn" onclick="closeModal()">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
             stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M18 6 6 18M6 6l12 12"/>
        </svg>
      </button>
    </div>
    <div class="modal-body" id="modalBody"></div>
    <div class="modal-footer" id="modalFooter">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn btn-primary" id="modalConfirm">确定</button>
    </div>
  </div>
</div>

<div class="drop-overlay" id="dropOverlay" hidden>
  <div class="drop-overlay-card">
    <svg viewBox="0 0 24 24" width="44" height="44" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
    <b>松开即可上传</b>
    <span>文件和文件夹都可以，文件夹会保留空目录结构</span>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const BASE_URL=%%BASE_URL_JS%%;
const READONLY=%%READONLY_JS%%;
const THEME=%%THEME_JS%%;
const CAN_SHARE=%%CAN_SHARE_JS%%;
const BASE_PATH=currentDir();
function joinVpath(base,rel){
  const a=(base||"").replace(/^[/]+|[/]+$/g,"");
  const b=(rel||"").replace(/^[/]+|[/]+$/g,"");
  return a?(b?a+"/"+b:a):b;
}
function vpathUrl(v){
  const p=(v||"").replace(/^[/]+|[/]+$/g,"");
  return p?("/"+p.split("/").map(encodeURIComponent).join("/")+"/"):"/";
}

function applyTheme(t){
  document.documentElement.setAttribute("data-theme",t);
  localStorage.setItem("lanshare_theme",t);
  document.querySelector('meta[name="theme-color"]').content=t==="dark"?"#09090b":"#4f46e5";
}
applyTheme(localStorage.getItem("lanshare_theme")||THEME||"light");
document.getElementById("themeBtn").addEventListener("click",()=>{
  applyTheme(document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark");
});
function escapeHtml(s){const d=document.createElement("div");d.textContent=s;return d.innerHTML}
function copyText(t){try{navigator.clipboard.writeText(t);showToast(trs("已复制"),"ok")}catch(e){showToast(trs("复制失败"),"error")}}
function showToast(m,t="info"){const x=document.getElementById("toast");
x.textContent=m;x.className="toast show "+t;clearTimeout(showToast._t);
showToast._t=setTimeout(()=>x.classList.remove("show"),2400)}
async function apiPost(route,data){
  const r=await fetch("/__api__/"+route,{method:"POST",
  headers:{"Content-Type":"application/json"},body:JSON.stringify(data||{})});
  // 会话过期：直接回登录页，而不是把 JSON 错误弹出来
  if(r.status===401){location.href="/";throw new Error("登录已过期，请重新登录");}
  const j=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error(j.error||("HTTP "+r.status));e.status=r.status;throw e;}
  return j;
}
async function apiGetJson(route){
  const r=await fetch("/__api__/"+route,{headers:{"Accept":"application/json"}});
  if(r.status===401){location.href="/";throw new Error("登录已过期，请重新登录");}
  const j=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error(j.error||("HTTP "+r.status));e.status=r.status;throw e;}
  return j;
}
async function api(method,route,data){
  const opt={method,headers:{"Content-Type":"application/json"}};
  if(data) opt.body=JSON.stringify(data);
  const r=await fetch("/__api__/"+route,opt);
  if(r.status===401){location.href="/";throw new Error("登录已过期，请重新登录");}
  const j=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error(j.error||("HTTP "+r.status));e.status=r.status;throw e;}
  return j;
}
let currentFilter="all";
let searchMode="name";
const ORDER_KEY="lanshare_order_"+location.pathname;
let sortAsc=true,sortKey="name";
function applyFilters(){
  const q=document.getElementById("searchInput").value.toLowerCase().trim();
  document.querySelectorAll(".file-row").forEach(el=>{
    const name=(el.dataset.name||"").toLowerCase();
    const cat=el.dataset.cat||"";
    const matchName=!q||name.includes(q);
    const matchCat=currentFilter==="all"||cat===currentFilter;
    el.style.display=(matchName&&matchCat)?"":"none";
  });
}
document.getElementById("searchInput").addEventListener("input",()=>{
  if(searchMode==="name") applyFilters();
});
document.getElementById("searchInput").addEventListener("keydown",e=>{
  if(e.key==="Enter"&&searchMode==="content") contentSearch();
  if(e.key==="Enter"&&searchMode==="all") nameSearch();
});
document.getElementById("searchMode").addEventListener("change",e=>{
  searchMode=e.target.value;if(searchMode==="name") applyFilters();
});
document.querySelectorAll(".chip").forEach(chip=>chip.addEventListener("click",()=>{
  currentFilter=chip.dataset.filter;
  document.querySelectorAll(".chip").forEach(c=>c.classList.remove("active"));
  chip.classList.add("active");applyFilters();
}));
function sortList(key){
  if(key===sortKey) sortAsc=!sortAsc;else{sortKey=key;sortAsc=true;}
  const list=document.getElementById("fileList");
  const items=Array.from(list.querySelectorAll(".file-row"));
  items.sort((a,b)=>{
    let x=a.dataset[key],y=b.dataset[key];
    if(key==="size"||key==="time"){x=parseFloat(x);y=parseFloat(y);}
    else{x=(x||"").toLowerCase();y=(y||"").toLowerCase();}
    if(x<y) return sortAsc?-1:1;if(x>y) return sortAsc?1:-1;return 0;
  });
  items.forEach(it=>list.appendChild(it));
  localStorage.setItem(ORDER_KEY,JSON.stringify({key,asc:sortAsc}));
}
document.querySelectorAll(".sortable").forEach(el=>el.addEventListener("click",
  ()=>sortList(el.dataset.sort)));
(function restoreOrder(){
  try{const o=JSON.parse(localStorage.getItem(ORDER_KEY)||"{}");
    if(o.key){sortKey=o.key;sortAsc=!o.asc;sortList(o.key);}
  }catch(_){}
})();

function selectedRows(){
  return Array.from(document.querySelectorAll(".file-row"))
    .filter(r=>r.querySelector(".row-select").checked);
}
function updateBatchBar(){
  const rows=selectedRows();
  const all=document.querySelectorAll(".row-select");
  const cnt=document.getElementById("batchCount");
  if(cnt) cnt.textContent=rows.length;
  const bar=document.getElementById("batchBar");
  if(bar) bar.classList.toggle("show",rows.length>0);
  const sa=document.getElementById("selectAll");
  if(sa){sa.checked=all.length>0&&rows.length===all.length;
    sa.indeterminate=rows.length>0&&rows.length<all.length;}
  document.querySelectorAll(".file-row").forEach(r=>{
    r.classList.toggle("selected",r.querySelector(".row-select").checked);
  });
}
const selectAllBox=document.getElementById("selectAll");
if(selectAllBox) selectAllBox.addEventListener("change",()=>{
  document.querySelectorAll(".row-select").forEach(c=>{c.checked=selectAllBox.checked});
  updateBatchBar();
});
document.getElementById("fileList").addEventListener("change",e=>{
  if(e.target.classList.contains("row-select")) updateBatchBar();
});
function openDestDialog(title, paths, action){
  openModal({title, bodyHtml:
    '<div class="field-row"><label>目标文件夹</label>'+
    '<input id="destPath" type="text" placeholder="留空=当前目录，或填 别名/子目录"></div>'+
    '<div style="color:var(--muted);font-size:12px">目标不存在会报错；重名自动加后缀。</div>',
    confirmText: action==="move"?"移动到这里":"复制到这里",
    onConfirm: async(v)=>{
      const dest = (v||"").trim() || currentDir();
      try{
        const res=await apiPost(action,{paths, dest});
        if(res.errors && res.errors.length){
          showToast(res.errors[0].error||"部分失败","error");
        }else{
          showToast("已完成 "+res.done+" 项","success");
        }
        closeModal(); setTimeout(()=>location.reload(),400);
      }catch(e){showToast(e.message,"error");}
    }});
}
const batchMoveBtn=document.getElementById("batchMove");
if(batchMoveBtn) batchMoveBtn.addEventListener("click",()=>{
  const rows=selectedRows(); if(!rows.length) return;
  openDestDialog("移动文件", rows.map(r=>fullPath(r.dataset.name)), "move");
});
const batchCopyBtn=document.getElementById("batchCopy");
if(batchCopyBtn) batchCopyBtn.addEventListener("click",()=>{
  const rows=selectedRows(); if(!rows.length) return;
  openDestDialog("复制文件", rows.map(r=>fullPath(r.dataset.name)), "copy");
});
async function nameSearch(){
  const q=document.getElementById("searchInput").value.trim();
  if(!q){showToast("请输入关键词","error");return;}
  openModal({title:"全盘搜索："+q,
    bodyHtml:'<div style="color:var(--muted);padding:12px 0">正在搜索…</div>',
    showFooter:false,wide:true});
  try{
    const res=await apiPost("search-name",{q,limit:80});
    const body=document.getElementById("modalBody");
    if(!res.results.length){
      body.innerHTML='<div style="color:var(--muted);padding:12px 0">无结果</div>';return;
    }
    body.innerHTML=res.results.map(r=>
      '<div style="padding:9px 0;border-bottom:1px solid var(--border)">'+
      '<a href="'+r.url+(r.is_dir?'/':'')+'" style="font-weight:600">'+
      escapeHtml(r.name)+'</a><div style="color:var(--muted);font-size:12px">'+
      escapeHtml(r.path)+'</div></div>').join("");
  }catch(e){
    document.getElementById("modalBody").innerHTML=
      '<div style="color:var(--danger);padding:12px 0">'+escapeHtml(e.message)+'</div>';
  }
}
const batchClearBtn=document.getElementById("batchClear");
if(batchClearBtn) batchClearBtn.addEventListener("click",()=>{
  document.querySelectorAll(".row-select").forEach(c=>c.checked=false);
  updateBatchBar();
});
const batchDeleteBtn=document.getElementById("batchDelete");
if(batchDeleteBtn) batchDeleteBtn.addEventListener("click",async()=>{
  const rows=selectedRows();if(!rows.length) return;
  if(!confirm(`确定删除 ${rows.length} 项？此操作不可恢复。`)) return;
  const paths=rows.map(r=>fullPath(r.dataset.name));
  try{await apiPost("batch-delete",{paths});
    showToast(`已删除 ${rows.length} 项`,"success");
    setTimeout(()=>location.reload(),500);
  }catch(e){showToast(e.message,"error");}
});
const batchZipBtn=document.getElementById("batchZip");
if(batchZipBtn) batchZipBtn.addEventListener("click",async()=>{
  const rows=selectedRows();if(!rows.length) return;
  const paths=rows.map(r=>fullPath(r.dataset.name));
  const btn=document.getElementById("batchZip");btn.disabled=true;
  try{const res=await apiPost("batch-zip",{paths});
    window.location="/__zip_download__/"+res.token;
    showToast("打包完成","success");
  }catch(e){showToast(e.message,"error");}
  finally{btn.disabled=false;}
});
function currentDir(){return decodeURIComponent(location.pathname).replace(/^[/]+|[/]+$/g,"")}
function fullPath(name){const d=currentDir();return d?d+"/"+name:name}
let modalCallback=null;
function openModal({title,bodyHtml,confirmText="确定",onConfirm=null,
                    showFooter=true,wide=false}){
  document.getElementById("modalTitle").textContent=title;
  document.getElementById("modalBody").innerHTML=bodyHtml||"";
  document.getElementById("modalCard").classList.toggle("wide",wide);
  const footer=document.getElementById("modalFooter");
  const btn=document.getElementById("modalConfirm");
  if(showFooter){footer.style.display="flex";btn.textContent=confirmText;
    btn.style.display=onConfirm?"":"none";modalCallback=onConfirm;
  }else{footer.style.display="none";modalCallback=null;}
  document.getElementById("modal").classList.add("show");
  const inp=document.querySelector("#modalBody input");
  if(inp) setTimeout(()=>{inp.focus();inp.select();},50);
}
function closeModal(){document.getElementById("modal").classList.remove("show");modalCallback=null}
document.getElementById("modalConfirm").addEventListener("click",()=>{
  if(!modalCallback) return;
  const inp=document.querySelector("#modalBody input");
  modalCallback(inp?inp.value.trim():null);
});

/* ---------- 我的回收站 ---------- */
function fmtBytes(n){
  n = Number(n)||0;
  if(n>=1073741824) return (n/1073741824).toFixed(1)+" GB";
  if(n>=1048576) return (n/1048576).toFixed(1)+" MB";
  if(n>=1024) return (n/1024).toFixed(1)+" KB";
  return n+" B";
}
function openPwd(){
  if(!%%CAN_WRITE_JS%%){location.href="/login";return;}
  openModal({title:"修改密码",confirmText:"保存",bodyHtml:
    '<div class="field"><label>当前密码</label>'+
    '<input id="pwdOld" type="password" autocomplete="current-password"></div>'+
    '<div class="field"><label>新密码</label>'+
    '<input id="pwdNew" type="password" autocomplete="new-password"></div>'+
    '<div class="field"><label>确认新密码</label>'+
    '<input id="pwdNew2" type="password" autocomplete="new-password"></div>',
   onConfirm: async ()=>{
     const o=(document.getElementById("pwdOld")||{}).value||"";
     const n=(document.getElementById("pwdNew")||{}).value||"";
     const n2=(document.getElementById("pwdNew2")||{}).value||"";
     if(n!==n2){showToast("两次输入不一致","error");return;}
     if(n.length<6){showToast("新密码至少 6 位","error");return;}
     try{await apiPost("password",{old:o,new:n});
       showToast("密码已修改");closeModal();}
     catch(e){showToast(e.message,"error");}
   }});
}
const SHARE_MGR={items:[],q:"",page:0,size:6};
function shareMgrFiltered(){
  const q=(SHARE_MGR.q||"").trim().toLowerCase();
  if(!q) return SHARE_MGR.items;
  return SHARE_MGR.items.filter(it=>{
    const name=(it.path||"").split("/").filter(Boolean).pop()||"";
    return (it.path||"").toLowerCase().includes(q)||name.toLowerCase().includes(q);
  });
}
function shareMgrRow(it){
  const url=(SHARE_MGR.base||location.origin)+"/__share__/"+it.token+"/";
  const exp=it.expires?new Date(it.expires*1000).toLocaleString():"永久";
  const remainV=it.max_views>0?(it.max_views-(it.views||0)):"∞";
  const name=(it.path||"").split("/").filter(Boolean).pop()||it.path;
  const checked=SHARE_MGR.selected&&SHARE_MGR.selected.has(it.token)?' checked':'';
  return '<div class="share-row">'+
    '<label class="share-chk"><input type="checkbox" data-token="'+it.token+'"'+checked+
    ' onchange="shareMgrSelect(this)"></label>'+
    '<div class="share-main"><div class="share-name">'+escapeHtml(name)+
    (it.has_password?' <span class="tag">密码</span>':'')+
    (it.once?' <span class="tag">一次性</span>':'')+'</div>'+
    '<div class="share-meta">'+escapeHtml(it.path||"")+' · '+(it.accesses||0)+' 次访问 · '+
    '剩余查看 '+remainV+' 次 · '+exp+'</div></div>'+
    '<div class="share-acts">'+
    '<button class="btn btn-ghost" data-url="'+escapeHtml(url)+'" onclick="copyShareUrl(this.dataset.url)">复制</button>'+
    '<button class="btn btn-ghost" data-token="'+it.token+'" onclick="sharePoster(this.dataset.token)">海报</button>'+
    '<button class="btn btn-ghost" data-token="'+it.token+'" onclick="delShareLink(this.dataset.token)">删除</button>'+
    '</div></div>';
}
function shareMgrRender(){
  const body=document.getElementById("shareListBody"); if(!body) return;
  const items=shareMgrFiltered();
  const pages=Math.max(1,Math.ceil(items.length/SHARE_MGR.size));
  if(SHARE_MGR.page>=pages) SHARE_MGR.page=pages-1;
  const start=SHARE_MGR.page*SHARE_MGR.size;
  const pageItems=items.slice(start,start+SHARE_MGR.size);
  body.innerHTML=pageItems.map(shareMgrRow).join("")||
    '<div style="color:var(--muted);padding:12px 0">'+
    (SHARE_MGR.q?"没有匹配的分享链接":"暂无分享链接")+'</div>';
  const cnt=document.getElementById("shareCount");
  if(cnt) cnt.textContent=(SHARE_MGR.q?items.length+" 条匹配 / ":"")+SHARE_MGR.items.length+" 条";
  const pg=document.getElementById("sharePager");
  if(pg) pg.textContent=(SHARE_MGR.page+1)+" / "+pages;
  const prev=document.getElementById("sharePrev"), next=document.getElementById("shareNext");
  if(prev) prev.disabled=SHARE_MGR.page<=0;
  if(next) next.disabled=SHARE_MGR.page>=pages-1;
}
function shareMgrSearch(v){SHARE_MGR.q=v||"";SHARE_MGR.page=0;shareMgrRender();}
function shareMgrPage(d){
  const items=shareMgrFiltered();
  const pages=Math.max(1,Math.ceil(items.length/SHARE_MGR.size));
  SHARE_MGR.page=Math.max(0,Math.min(pages-1,SHARE_MGR.page+d));
  shareMgrRender();
}
function shareMgrSelect(el){
  if(!SHARE_MGR.selected) SHARE_MGR.selected=new Set();
  if(el.checked) SHARE_MGR.selected.add(el.dataset.token);
  else SHARE_MGR.selected.delete(el.dataset.token);
}
function shareMgrSelectPage(){
  const items=shareMgrFiltered();
  const start=SHARE_MGR.page*SHARE_MGR.size;
  const pageItems=items.slice(start,start+SHARE_MGR.size);
  if(!SHARE_MGR.selected) SHARE_MGR.selected=new Set();
  const all=pageItems.length&&pageItems.every(x=>SHARE_MGR.selected.has(x.token));
  for(const it of pageItems){
    if(all) SHARE_MGR.selected.delete(it.token);
    else SHARE_MGR.selected.add(it.token);
  }
  shareMgrRender();
}
async function sharePwdApply(){
  const tokens=Array.from(SHARE_MGR.selected||[]);
  if(!tokens.length){showToast("请先勾选分享链接","error");return;}
  const pwd=(document.getElementById("sharePwd")||{}).value||"";
  if(!confirm("给 "+tokens.length+" 个分享"+(pwd?"设置新密码？":"取消访问密码？"))) return;
  try{
    const r=await apiPost("shares/password",{tokens:tokens,password:pwd});
    showToast("已更新 "+(r.updated||0)+" 个分享","success");
    SHARE_MGR.selected=new Set();
    openShareMgr();
  }catch(e){showToast(e.message,"error");}
}

async function openNearby(){
  openModal({title:"附近设备", showFooter:false,
    bodyHtml:'<div class="nearby-note">扫描当前局域网内运行 LanShare 的设备。双方需在同一网段，并放行 UDP 37021；跨 VLAN 可手动添加地址。</div>'+
             '<div style="display:flex;gap:8px;margin:10px 0">'+
             '<input id="nearbyManual" class="input" style="flex:1" placeholder="'+trs("http://192.168.1.10:8765")+'" autocomplete="off">'+
             '<button class="btn btn-ghost" onclick="nearbyAddManual()">'+trs("手动添加")+'</button></div>'+
             '<div id="nearbyList"><div class="nearby-note">正在扫描局域网…</div></div>'+
             '<div style="margin-top:12px;display:flex;gap:8px"><button class="btn btn-ghost" onclick="nearbyRefresh()">'+trs("刷新")+'</button></div>'});
  await nearbyRefresh();
}
async function nearbyAddManual(){
  const el=document.getElementById("nearbyManual"); if(!el) return;
  const url=el.value.trim(); if(!url) return;
  try{
    await api("POST","nearby/add",{url:url});
    showToast(trs("已添加"),"success");
    el.value="";
    await nearbyRefresh();
  }catch(e){showToast(e.message,"error");}
}
async function nearbyRefresh(){
  const box=document.getElementById("nearbyList"); if(!box) return;
  box.innerHTML='<div class="nearby-note">正在扫描局域网…</div>';
  try{
    const res=await apiGetJson("nearby");
    const peers=(res.peers||[]).filter(p=>!p.self);
    const recent=(res.recent||[]).filter(p=>!peers.some(x=>x.url===p.url));
    box.innerHTML="";
    const addRow=(p,offline)=>{
      const row=document.createElement("div"); row.className="nearby-row"+(offline?" nearby-off":"");
      const main=document.createElement("div"); main.className="nearby-main";
      const nm=document.createElement("div"); nm.className="nearby-name";
      nm.textContent=p.name||p.host||"LanShare";
      if(offline){ const t=document.createElement("span"); t.className="nearby-self"; t.textContent="离线"; nm.appendChild(t); }
      const ad=document.createElement("div"); ad.className="nearby-addr";
      ad.textContent=(p.url||"")+(p.version?(" · v"+p.version):"");
      main.appendChild(nm); main.appendChild(ad);
      if(offline&&p.last_seen){
        const when=document.createElement("div"); when.className="nearby-when";
        when.textContent="最近 "+new Date(p.last_seen*1000).toLocaleString();
        main.appendChild(when);
      }
      const acts=document.createElement("div"); acts.className="nearby-acts";
      if(!offline){
        const b1=document.createElement("button"); b1.className="btn btn-ghost"; b1.textContent="打开";
        b1.onclick=()=>window.open(p.url,"_blank","noopener");
        acts.appendChild(b1);
      }
      const b2=document.createElement("button"); b2.className="btn btn-ghost"; b2.textContent="复制地址";
      b2.onclick=()=>copyShareUrl(p.url);
      acts.appendChild(b2);
      row.appendChild(main); row.appendChild(acts); box.appendChild(row);
    };
    if(!peers.length){
      box.innerHTML = recent.length
        ? '<div class="nearby-note">当前没有在线设备。</div>'
        : '<div class="nearby-note">未发现其他设备。确认双方都开启了 LanShare，且在同一局域网。</div>';
    }
    peers.forEach(p=>addRow(p,false));
    if(recent.length){
      const h=document.createElement("div"); h.className="nearby-note";
      h.style.marginTop="14px"; h.innerHTML='最近设备 <a href="javascript:void(0)" onclick="nearbyClearRecent()" style="float:right">清除记录</a>';
      box.appendChild(h);
      recent.forEach(p=>addRow(p,true));
    }
  }catch(e){ box.innerHTML='<div class="nearby-note">扫描失败：'+ (e.message||e) +'</div>'; }
}
async function nearbyClearRecent(){
  if(!confirm("清除最近设备记录？")) return;
  try{ await api("DELETE","nearby/recent"); await nearbyRefresh(); }catch(e){ showToast(e.message,"error"); }
}


async function openShareMgr(){
  try{
    const res=await apiGetJson("shares");
    SHARE_MGR.items=res.shares||[];SHARE_MGR.base=res.base_url||location.origin;
    SHARE_MGR.q="";SHARE_MGR.page=0;
    SHARE_MGR.selected=new Set();
    openModal({title:"分享管理",showFooter:false,wide:true,
      bodyHtml:'<div class="share-tools">'+
        '<input id="shareSearch" type="search" placeholder="搜索文件或路径…" '+
        'oninput="shareMgrSearch(this.value)">'+
        '<span id="shareCount"></span>'+
        '<button class="btn btn-ghost" onclick="shareMgrSelectPage()">全选本页</button>'+
        '<input id="sharePwd" type="password" placeholder="新密码（留空=取消密码）" style="max-width:190px">'+
        '<button class="btn" onclick="sharePwdApply()">批量改密码</button></div>'+
        '<div id="shareListBody"></div>'+
        '<div class="share-pager"><button class="btn btn-ghost" id="sharePrev" '+
        'onclick="shareMgrPage(-1)">上一页</button><span id="sharePager"></span>'+
        '<button class="btn btn-ghost" id="shareNext" onclick="shareMgrPage(1)">下一页</button></div>'});
    shareMgrRender();
    const inp=document.getElementById("shareSearch"); if(inp) inp.focus();
  }catch(e){ showToast(e.message,"error"); }
}
function sharePoster(token){
  window.open("/__share__/"+token+"/poster.png","_blank");
}
function copyShareUrl(url){  const done=()=>showToast("已复制链接","success");
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(url).then(done).catch(()=>fallbackCopy(url,done));
  }else fallbackCopy(url,done);
}
function fallbackCopy(text,done){
  const ta=document.createElement("textarea");ta.value=text;document.body.appendChild(ta);
  ta.select();try{document.execCommand("copy")}catch(e){}
  ta.remove();done();
}
async function delShareLink(token){
  if(!confirm("确定删除这个分享链接？")) return;
  try{ await api("DELETE","shares/"+token); showToast("已删除","success"); openShareMgr(); }
  catch(e){ showToast(e.message,"error"); }
}
let TRASH_ITEMS=[];
function trashRows(items){
  return items.map(it=>{
    const d = new Date((it.deleted_at||0)*1000);
    const when = d.toLocaleString();
    const dev = it.device || "";
    const who = it.deleted_by || "-";
    return '<div class="trash-row"><div class="trash-main">'
      + '<span class="trash-name">'+(it.is_dir?"📁 ":"📄 ")+escapeHtml(it.name||"")+'</span>'
      + '<span class="trash-meta">'+fmtBytes(it.size)+' · '+when
      + ' · '+escapeHtml(dev||who)+'</span></div>'
      + '<div class="trash-acts">'
      + '<button class="btn btn-xs" data-id="'+it.id+'" '
      + 'onclick="trashRestore(this.dataset.id)">恢复</button>'
      + '<button class="btn btn-xs danger" data-id="'+it.id+'" '
      + 'onclick="trashPurge(this.dataset.id)">彻底删除</button>'
      + '</div></div>';
  }).join("");
}
function trashFilter(dev){
  const items=(TRASH_ITEMS||[]).filter(it=>!dev || (it.device||"")===dev);
  const box=document.getElementById("trashListBody");
  if(box) box.innerHTML=trashRows(items)||'<p class="muted">回收站是空的</p>';
}
async function openMyTrash(){
  try{
    const res = await apiGetJson("trash");
    TRASH_ITEMS = res.items || [];
    const devices = Array.from(new Set(TRASH_ITEMS.map(it=>it.device||""))).filter(Boolean);
    const opts = ['<option value="">全部设备</option>']
      .concat(devices.map(d=>'<option value="'+escapeHtml(d)+'">'+escapeHtml(d)+'</option>'))
      .join("");
    const head = devices.length ? '<div class="trash-tools"><label>设备</label>'
      + '<select onchange="trashFilter(this.value)">'+opts+'</select></div>' : "";
    openModal({title:"回收站", wide:true, showFooter:false,
      bodyHtml: head+'<div id="trashListBody">'
        + (trashRows(TRASH_ITEMS)||'<p class="muted">回收站是空的</p>')
        + '</div>'});
  }catch(e){ showToast(e.message,"error"); }
}
async function trashRestore(id){
  try{ await apiPost("trash/restore",{id}); showToast("已恢复","success");
    setTimeout(()=>location.reload(),400);
  }catch(e){ showToast(e.message,"error"); }
}
async function trashPurge(id){
  if(!confirm("彻底删除后无法恢复，确定？")) return;
  try{ await apiPost("trash/purge",{id}); showToast("已彻底删除","success");
    openMyTrash();
  }catch(e){ showToast(e.message,"error"); }
}

/* ---------- 右键菜单 / 属性 ---------- */
(function(){
  const menu = document.getElementById("ctxMenu");
  if(!menu) return;
  function closeCtx(){ menu.hidden = true; menu.innerHTML = ""; }
  function addCtx(label, fn, danger){
    const b = document.createElement("button");
    b.type = "button"; b.className = "ctx-item" + (danger ? " danger" : "");
    b.textContent = label;
    b.addEventListener("click", ev=>{ ev.stopPropagation(); closeCtx(); fn(); });
    menu.appendChild(b);
  }
  function sep(){ const d=document.createElement("div"); d.className="ctx-sep"; menu.appendChild(d); }
  document.getElementById("fileList").addEventListener("contextmenu", e=>{
    const row = e.target.closest(".file-row");
    if(!row){ closeCtx(); return; }
    e.preventDefault();
    const name = row.dataset.name;
    const isDir = row.classList.contains("is-dir");
    const link = row.querySelector("a.col-name");
    menu.innerHTML = "";
    if(link && !isDir) addCtx("下载", ()=>{ location.href = link.href; });
    const pv = row.querySelector('button[data-act="preview"]');
    if(pv) addCtx("预览", ()=>{ pv.click(); });
    const sh = row.querySelector('button[data-act="share"]');
    if(sh) addCtx("分享文件", ()=>{ sh.click(); });
    sep();
    addCtx("重命名", ()=>{ renameItem(name); });
    addCtx(isDir ? "移动文件夹" : "移动文件", ()=>{ openDestDialog("移动文件", [fullPath(name)], "move"); });
    addCtx(isDir ? "复制文件夹" : "复制文件", ()=>{ openDestDialog("复制文件", [fullPath(name)], "copy"); });
    sep();
    addCtx("复制链接", ()=>{
      const url = location.origin + "/" + encodeURI(fullPath(name)).replace(/#/g, "%23");
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject())
        .then(()=>showToast("已复制链接","success"))
        .catch(()=>prompt("复制链接", url));
    });
    addCtx("标签与备注", ()=>{ openMetaDialog(fullPath(name)); });
    addCtx("属性", ()=>{ showProps(row, name, isDir); });
    if(!isDir && link){ sep(); addCtx("删除", ()=>{ deleteItem(name); }, true); }
    if(isDir){ sep(); addCtx("删除", ()=>{ deleteItem(name); }, true); }
    const rect = row.getBoundingClientRect();
    menu.hidden = false;
    const mw = menu.offsetWidth || 170, mh = menu.offsetHeight || 220;
    let left = Math.min(e.clientX, window.innerWidth - mw - 8);
    let top = Math.min(e.clientY, window.innerHeight - mh - 8);
    menu.style.left = Math.max(8, left) + "px";
    menu.style.top = Math.max(8, top) + "px";
  });
  document.addEventListener("click", e=>{ if(!menu.contains(e.target)) closeCtx(); });
  window.addEventListener("blur", closeCtx);
  window.addEventListener("scroll", closeCtx, true);
  document.addEventListener("keydown", e=>{ if(e.key === "Escape") closeCtx(); });

  function showProps(row, name, isDir){
    const sizeEl = row.querySelector(".col-size");
    const timeEl = row.querySelector(".col-time");
    const size = sizeEl ? sizeEl.textContent.trim() : "—";
    const time = timeEl ? timeEl.textContent.trim() : "—";
    const kind = isDir ? "文件夹" : ((name.split(".").pop() || "").toUpperCase() || "文件");
    openModal({title:"属性", bodyHtml:
      '<dl class="prop-list">'
      + '<dt>名称</dt><dd>' + escapeHtml(name) + '</dd>'
      + '<dt>类型</dt><dd>' + escapeHtml(kind) + '</dd>'
      + '<dt>大小</dt><dd>' + escapeHtml(size) + '</dd>'
      + '<dt>修改时间</dt><dd>' + escapeHtml(time) + '</dd>'
      + '<dt>路径</dt><dd>' + escapeHtml(fullPath(name)) + '</dd>'
      + '</dl>',
      confirmText:"关闭", cancelText:"取消",
      onConfirm:()=>closeModal()});
  }

  async function openMetaDialog(path){
    let meta={tags:[],note:""};
    try{ meta=await apiGetJson("file-meta?path="+encodeURIComponent(path)); }catch(e){}
    const tags=escapeHtml((meta.tags||[]).join(", "));
    const note=escapeHtml(meta.note||"");
    openModal({title:"标签与备注",bodyHtml:
      '<div class="field-row"><label>标签（逗号分隔，最多 8 个）</label>'
      +'<input id="metaTags" type="text" placeholder="例如：合同, 2026, 待审核" value="'+tags+'"></div>'
      +'<div class="field-row"><label>备注</label>'
      +'<textarea id="metaNote" rows="4" placeholder="给这个文件写一句备注">'+note+'</textarea></div>',
      confirmText:"保存",
      onConfirm:async()=>{
        try{
          await apiPost("file-meta",{
            path:path,
            tags:document.getElementById("metaTags").value,
            note:document.getElementById("metaNote").value});
          showToast("已保存","success"); closeModal();
          setTimeout(()=>location.reload(),250);
        }catch(e){ showToast(e.message,"error"); }
      }});
  }
})();

document.getElementById("modal").addEventListener("click",e=>{
  if(e.target.id==="modal") closeModal();
});
document.addEventListener("keydown",e=>{if(e.key==="Escape") closeModal()});

document.getElementById("fileList").addEventListener("click",e=>{
  const btn=e.target.closest("button[data-act]");
  if(btn){
    const act=btn.dataset.act;
    if(act==="rename") renameItem(btn.dataset.name);
    else if(act==="delete") deleteItem(btn.dataset.name);
    else if(act==="preview") openPreview(btn.dataset.preview);
    else if(act==="share") openShareDialog(btn.dataset.share);
    e.preventDefault();return;
  }
  const link=e.target.closest("a.col-name[data-preview]");
  if(link&&link.dataset.preview){e.preventDefault();openPreview(link.dataset.preview);}
});
function renameItem(name){
  openModal({title:"重命名",
    bodyHtml:'<div class="field-row"><label>新名称</label><input type="text" value="'
      +escapeHtml(name)+'"></div>',
    confirmText:"重命名",
    onConfirm:async(v)=>{
      if(!v||v===name) return closeModal();
      try{await apiPost("rename",{old:fullPath(name),new:v});
        closeModal();showToast("重命名成功","success");
        setTimeout(()=>location.reload(),400);
      }catch(e){showToast(e.message,"error");}
    }});
}
function deleteItem(name){
  if(!confirm(`确定删除 "${name}"？`)) return;
  apiPost("delete",{path:fullPath(name)}).then(()=>{
    showToast("已删除","success");setTimeout(()=>location.reload(),400);
  }).catch(e=>showToast(e.message,"error"));
}
function newFolder(){
  openModal({title:"新建文件夹",
    bodyHtml:'<div class="field-row"><label>文件夹名称</label><input type="text"></div>',
    confirmText:"创建",
    onConfirm:async(v)=>{
      if(!v) return closeModal();
      try{await apiPost("mkdir",{name:v,parent:currentDir()});
        closeModal();showToast("创建成功","success");
        setTimeout(()=>location.reload(),400);
      }catch(e){showToast(e.message,"error");}
    }});
}
function openPreview(encodedPath){
  const path=decodeURIComponent(encodedPath);
  const name=path.split("/").pop();
  const ext=name.split(".").pop().toLowerCase();
  const url="/"+encodeURI(path);
  let body;
  if(["jpg","jpeg","png","gif","webp","svg","bmp","ico"].includes(ext)){
    body='<div class="preview-img-wrap" title="点击放大">'+
      '<img src="'+url+'" alt="" onclick="openLightbox(this.src)"></div>';
  }else if(["mp4","webm","mkv","mov","m4v"].includes(ext)){
    body='<video class="preview-video" src="'+url+'" controls autoplay '+
      'playsinline preload="metadata"></video>';
  }else if(["mp3","wav","flac","ogg","m4a","aac"].includes(ext)){
    body='<audio class="preview-audio" src="'+url+'" controls autoplay></audio>';
  }else if(ext==="pdf"){
    body='<iframe class="preview-frame" style="height:76vh" '+
      'src="/__preview__/'+encodeURI(path)+'"></iframe>';
  }else if(["txt","md","py","js","ts","html","css","json","xml","yaml","yml","log","csv","ini","conf","sh","bat","c","cpp","h","java","go","rs","sql"].includes(ext)){
    body='<iframe class="preview-frame" src="/__preview__/'+encodeURI(path)+'"></iframe>';
  }else{
    body='<div style="padding:40px;text-align:center;color:var(--muted)">该类型不支持预览<br><br><a class="btn" href="'+url+'" download>下载文件</a></div>';
  }
  openModal({title:escapeHtml(name),bodyHtml:body,showFooter:false,wide:true});
}
function openLightbox(url){
  let box=document.getElementById("lightbox");
  if(!box){
    box=document.createElement("div");
    box.id="lightbox";
    box.innerHTML='<img alt="">';
    box.addEventListener("click",()=>box.classList.remove("on"));
    document.body.appendChild(box);
  }
  box.querySelector("img").src=url;
  box.classList.add("on");
}
function openShareDialog(encodedPath){
  const path=decodeURIComponent(encodedPath);
  const body=`
    <div class="field-row"><label>有效期</label>
      <select id="shareTtl">
        <option value="3600">1 小时</option>
        <option value="86400" selected>1 天</option>
        <option value="604800">7 天</option>
        <option value="2592000">30 天</option>
        <option value="once">一次性链接（下载 1 次后失效）</option>
        <option value="0">永久有效</option>
      </select></div>
    <div class="field-row"><label>访问密码（可选）</label>
      <input id="sharePwd" type="text" placeholder="留空则无密码"></div>
    <div class="field-row"><label>下载次数上限（0 为不限）</label>
      <input id="shareMax" type="number" value="0" min="0"></div>
    <div class="field-row"><label>查看次数上限（0 为不限）</label>
      <input id="shareViews" type="number" value="0" min="0"></div>
    <div class="field-row"><label>访问范围</label>
      <select id="shareAllow" onchange="document.getElementById('shareIpsRow').style.display=this.value==='ip'?'':'none'">
        <option value="any" selected>任何人</option>
        <option value="lan">仅内网</option>
        <option value="ip">指定 IP / 网段</option>
      </select></div>
    <div class="field-row" id="shareIpsRow" style="display:none"><label>允许的 IP</label>
      <input id="shareIps" type="text" placeholder="例如 192.168.1.0/24, 10.0.0.5"></div>
    <div id="shareResult"></div>`;
  openModal({title:"分享文件",bodyHtml:body,confirmText:"创建链接",
    onConfirm:async()=>{
      const ttlRaw=document.getElementById("shareTtl").value;
      const once=ttlRaw==="once";
      const ttl=once?604800:parseInt(ttlRaw);
      const pwd=document.getElementById("sharePwd").value;
      const max=once?1:(parseInt(document.getElementById("shareMax").value)||0);
      const maxViews=parseInt(document.getElementById("shareViews").value)||0;
      const allow=document.getElementById("shareAllow").value;
      const allowIps=document.getElementById("shareIps").value;
      try{
        const res=await apiPost("share-create",{path,ttl,password:pwd,max_downloads:max,
          max_views:maxViews,allow,allow_ips:allowIps});
        const full=res.url;
        document.getElementById("shareResult").innerHTML=
          '<div class="share-result">🔗 <a href="'+full+'" target="_blank">'+escapeHtml(full)+'</a>'+
          '<div style="margin-top:12px;text-align:center">'+
          '<img src="/__qr__/share/'+res.token+'" width="150" height="150" alt="二维码" '+
          'style="border-radius:8px;background:#fff;padding:6px"></div>'+
          '<div style="text-align:center;color:var(--muted);font-size:12px;margin-top:6px">'+
          '手机相机扫码即可打开</div>'+
          '<div style="text-align:center;margin-top:10px">'+
          '<a class="btn btn-ghost" href="/__share__/'+res.token+'/poster.png'+
          (pwd?'?pwd='+encodeURIComponent(pwd):'')+'" download>'+
          '下载二维码海报</a></div></div>';
        document.getElementById("modalConfirm").style.display="none";
        showToast("分享链接已创建","success");
      }catch(e){showToast(e.message,"error");}
    }});
}
const dropZone=document.getElementById("dropZone");
const fileInput=document.getElementById("fileInput");
const dirInput=document.getElementById("dirInput");
if(dropZone&&fileInput&&dirInput){
fileInput.addEventListener("click",()=>{fileInput.value=""});
dirInput.addEventListener("click",()=>{dirInput.value=""});
fileInput.addEventListener("change",()=>uploadFiles(fileInput.files,""));
dirInput.addEventListener("change",()=>uploadFiles(dirInput.files,"dir"));
dropZone.addEventListener("click",e=>{if(e.target.closest("label,input,button,a,select,textarea,[role='button'],[onclick]")) return;fileInput.click()});
["dragenter","dragover"].forEach(ev=>dropZone.addEventListener(ev,e=>{
  e.preventDefault();dropZone.classList.add("dragover");
}));
["dragleave","drop"].forEach(ev=>dropZone.addEventListener(ev,e=>{
  e.preventDefault();dropZone.classList.remove("dragover");
}));
async function dropEntries(dt){
  const items=[],dirs=new Set();
  const entries=[];
  if(dt.items){
    for(const it of dt.items){
      if(it.kind!=="file") continue;
      const en=it.webkitGetAsEntry&&it.webkitGetAsEntry();
      if(en) entries.push(en);
    }
  }
  if(!entries.length){
    for(const f of dt.files) items.push({file:f,relPath:f.name});
    return {items,dirs};
  }
  async function walk(entry,path){
    if(entry.isFile){
      const f=await new Promise((res,rej)=>entry.file(res,rej));
      items.push({file:f,relPath:path+entry.name});
    }else if(entry.isDirectory){
      const dir=path+entry.name;dirs.add(dir);
      const reader=entry.createReader();let batch;
      do{
        batch=await new Promise((res,rej)=>reader.readEntries(res,rej));
        for(const child of batch) await walk(child,dir+"/");
      }while(batch.length);
    }
  }
  for(const en of entries) await walk(en,"");
  if(!items.length&&!dirs.size&&dt.files){
    for(const f of dt.files) items.push({file:f,relPath:f.name});
  }
  return {items,dirs};
}
window.dropEntries=dropEntries;
dropZone.addEventListener("drop",async e=>{
  e.preventDefault();dropZone.classList.remove("dragover");
  if(e.dataTransfer.items&&e.dataTransfer.items.length){
    showToast("正在读取文件夹…","info");
    try{
      const r=await dropEntries(e.dataTransfer);
      if(r.items.length||r.dirs.size) await uploadItems(r.items,[...r.dirs]);
    }catch(err){showToast("读取文件夹失败："+err.message,"error");}
  }else if(e.dataTransfer.files.length){
    uploadFiles(e.dataTransfer.files,"");
  }
});
}
const dropOverlay=document.getElementById("dropOverlay");
let dragDepth=0;
if(dropOverlay&&dropZone){
  document.addEventListener("dragenter",e=>{
    if(!e.dataTransfer||!Array.from(e.dataTransfer.types||[]).includes("Files")) return;
    dragDepth++;dropOverlay.hidden=false;
  });
  document.addEventListener("dragleave",()=>{
    dragDepth=Math.max(0,dragDepth-1);
    if(!dragDepth) dropOverlay.hidden=true;
  });
  document.addEventListener("drop",()=>{dragDepth=0;dropOverlay.hidden=true});
}
document.addEventListener("dragover",e=>{
  const dt=e.dataTransfer;
  if(dt&&(Array.from(dt.types||[]).includes("Files")||(dt.files&&dt.files.length))){
    e.preventDefault();
  }
});
document.addEventListener("drop",async e=>{
  const dt=e.dataTransfer;
  if(!dt||!(Array.from(dt.types||[]).includes("Files")||(dt.files&&dt.files.length))) return;
  // 页面任意位置松手都不应触发浏览器打开/下载文件
  if(!e.defaultPrevented) e.preventDefault();
  dragDepth=0; if(dropOverlay) dropOverlay.hidden=true;
  if(dropZone&&dropZone.contains(e.target)) return;
  e.preventDefault();
  try{
    const r=await window.dropEntries(dt);
    if(r.items.length||r.dirs.size) await uploadItems(r.items,[...r.dirs]);
  }catch(err){ showToast("读取文件夹失败："+err.message,"error"); }
});
const btnUpload=document.getElementById("btnUpload");
const btnUploadDir=document.getElementById("btnUploadDir");
const btnNewFolder=document.getElementById("btnNewFolder");
const btnRefresh=document.getElementById("btnRefresh");
const zipInput=document.getElementById("zipInput");
const btnUploadZip=document.getElementById("btnUploadZip");
if(btnUpload&&fileInput) btnUpload.addEventListener("click",()=>fileInput.click());
if(btnUploadDir&&dirInput) btnUploadDir.addEventListener("click",()=>dirInput.click());
if(zipInput) zipInput.addEventListener("click",()=>{zipInput.value=""});
if(btnUploadZip&&zipInput) btnUploadZip.addEventListener("click",()=>zipInput.click());
if(zipInput) zipInput.addEventListener("change",()=>{
  if(zipInput.files&&zipInput.files[0]) uploadZip(zipInput.files[0]);
});
if(btnNewFolder) btnNewFolder.addEventListener("click",()=>newFolder());
if(btnRefresh) btnRefresh.addEventListener("click",()=>{
  if(typeof UPLOAD!=="undefined"&&UPLOAD.running){
    showToast("正在上传，完成后会自动刷新","info");return;
  }
  location.reload();
});
window.addEventListener("beforeunload",e=>{
  if(typeof UPLOAD!=="undefined"&&UPLOAD.running){
    e.preventDefault();e.returnValue="";
  }
});
const CHUNK_SIZE=5*1024*1024;
function setProgress(html){document.getElementById("progress").innerHTML=html}
const UPSTORE="lanshare_up_"+location.pathname;
function upKey(f,rel,base){return joinVpath(base||"",rel||"")+"|"+f.name+"|"+f.size+"|"+(f.lastModified||0);}
function upLoad(){try{return JSON.parse(localStorage.getItem(UPSTORE)||"{}")}catch(e){return {}}}
function upSave(m){try{localStorage.setItem(UPSTORE,JSON.stringify(m))}catch(e){}}
const QDB_NAME="lanshare_queue";
function qOpen(){
  return new Promise((res,rej)=>{
    if(!window.indexedDB) return rej(new Error("no idb"));
    const r=indexedDB.open(QDB_NAME,1);
    r.onupgradeneeded=()=>{r.result.createObjectStore("items",{keyPath:"key"})};
    r.onsuccess=()=>res(r.result);
    r.onerror=()=>rej(r.error);
  });
}
async function qAll(){
  try{
    const db=await qOpen();
    return await new Promise((res,rej)=>{
      const tx=db.transaction("items","readonly");
      const rq=tx.objectStore("items").getAll();
      rq.onsuccess=()=>res(rq.result||[]);
      rq.onerror=()=>rej(rq.error);
    });
  }catch(e){return []}
}
async function qPut(item,uid){
  if(!window.indexedDB) return;
  try{
    const db=await qOpen();
    const rec={key:upKey(item.file,item.relPath||"",
                    item.basePath!==undefined?item.basePath:BASE_PATH),name:item.file.name,
      size:item.file.size,rel:item.relPath||"",uid:uid||"",
      base:item.basePath!==undefined?item.basePath:BASE_PATH,
      owner:document.body.dataset.user||""};
    if(item.file.size<=64*1024*1024) rec.blob=item.file;
    await new Promise((res,rej)=>{
      const tx=db.transaction("items","readwrite");
      tx.objectStore("items").put(rec);
      tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);
    });
  }catch(e){}
}
async function qDel(key){
  if(!window.indexedDB) return;
  try{
    const db=await qOpen();
    await new Promise((res,rej)=>{
      const tx=db.transaction("items","readwrite");
      tx.objectStore("items").delete(key);
      tx.oncomplete=()=>res();tx.onerror=()=>rej(tx.error);
    });
  }catch(e){}
}
async function qRestore(){
  const rows=await qAll();
  if(!rows.length) return;
  const me=document.body.dataset.user||"";
  const mine=rows.filter(r=>!r.owner||r.owner===me);
  if(!mine.length) return;
  const blobs=mine.filter(r=>r.blob);
  for(const r of blobs){
    const it={file:r.blob,relPath:r.rel||r.name||"",
              basePath:r.base||"",fromResume:true,
              done:0,status:"wait",error:""};
    const why=badRelReason(joinVpath(it.basePath,it.relPath||it.file.name));
    UPLOAD.files.push(it);
    if(why){
      it.status="fail";it.error=why;it.invalid=true;
      UPLOAD.failures.push(it);
      continue;
    }
    UPLOAD.pending.push(it);
    UPLOAD.totalBytes+=r.blob.size;
    UPLOAD.totalCount++;
  }
  if(blobs.length){
    const auto = (()=>{try{return localStorage.getItem("ls_auto_resume")!=="0"}catch(e){return true}})();
    if(!auto && !confirm(trs("发现 ")+blobs.length+trs(" 个未完成上传，是否继续？")+String.fromCharCode(10)+
        trs("取消则保留记录，下次再继续。"))){
      showToast(trs("已保留 ")+blobs.length+trs(" 个未完成上传"),"info");
      upRender();return;
    }
    showToast(trs("已恢复 ")+blobs.length+trs(" 个未完成上传"),"info");
    upRender();processQueue();
  }
  const rest=mine.length-blobs.length;
  if(rest>0) showToast("还有 "+rest+" 个文件可续传，重新选择相同文件即可","info");
}
function sleep(ms){return new Promise(r=>setTimeout(r,ms));}
/* 带超时的 fetch：Wi-Fi 丢包时不要无限等，超时后交给分片重试 */
function fetchT(url,opts={},ms=120000){
  const ctrl=new AbortController();
  const src=opts.signal;
  const onAbort=()=>ctrl.abort();
  const timer=setTimeout(()=>ctrl.abort(),ms);
  if(src){
    if(src.aborted) ctrl.abort();
    else src.addEventListener("abort",onAbort,{once:true});
  }
  return fetch(url,{...opts,signal:ctrl.signal}).finally(()=>{
    clearTimeout(timer);
    if(src) src.removeEventListener("abort",onAbort);
  });
}
async function waitOnline(ms=60000){
  const end=Date.now()+ms;
  while(!navigator.onLine&&Date.now()<end) await sleep(1000);
  if(!navigator.onLine) throw new Error("网络已断开");
}
async function loadMore(link){
  const url=link.getAttribute("href");
  const old=link.textContent;
  link.textContent="加载中...";
  link.style.pointerEvents="none";
  try{
    const r=await fetch(url,{credentials:"same-origin"});
    const html=await r.text();
    const doc=new DOMParser().parseFromString(html,"text/html");
    const rows=doc.querySelectorAll("#fileList .file-row");
    const list=document.getElementById("fileList");
    rows.forEach(n=>list.appendChild(document.importNode(n,true)));
    const next=doc.querySelector("#moreBtn");
    if(next){
      link.setAttribute("href",next.getAttribute("href"));
      link.textContent="加载更多";
      link.style.pointerEvents="";
    }else{
      const bar=document.getElementById("moreBar");
      if(bar) bar.remove();
    }
    if(window.updateBatchBar) updateBatchBar();
  }catch(e){
    link.textContent=old;
    link.style.pointerEvents="";
    showToast("加载失败，请重试","error");
  }
  return false;
}

const UPLOAD={pending:[],running:false,paused:false,cancelled:false,
  cur:null,doneBytes:0,totalBytes:0,failures:[],doneCount:0,totalCount:0,
  summaryUntil:0,finishedAt:0,instantCount:0,files:[]};
const UP_PARALLEL=Math.max(1,Math.min(6,Number(document.body.dataset.parallel)||3));
function upSize(n){
  if(n<1024) return n+" B";
  if(n<1048576) return (n/1024).toFixed(1)+" KB";
  if(n<1073741824) return (n/1048576).toFixed(1)+" MB";
  return (n/1073741824).toFixed(2)+" GB";
}
function trs(s){try{return (typeof I18N!=="undefined"&&I18N[s])||s;}catch(e){return s;}}
const WIN_BAD=/[<>:"|?*]/;
const WIN_RESERVED=/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])([.]|$)/i;
function badNameReason(name){
  if(!name||!name.trim()) return "文件名为空";
  for(let i=0;i<name.length;i++){const c=name.charCodeAt(i);
    if(c<32||c===127) return '文件名不能包含字符 <>:"|?* 或控制字符';}
  if(WIN_BAD.test(name)) return '文件名不能包含字符 <>:"|?* 或控制字符';
  if(/[ .]$/.test(name)) return "文件名不能以空格或点结尾";
  if(WIN_RESERVED.test(name)) return "这是 Windows 保留文件名";
  if(name.length>200) return "文件名过长（超过 200 字符）";
  return "";
}
function badRelReason(rel){
  for(const part of (rel||"").split("/")){
    if(part==="."||part==="..") return "路径不能包含「.」或「..」";
    if(!part) continue;
    const why=badNameReason(part);
    if(why) return "「"+part+"」："+why;
  }
  return "";
}
function upRender(){
  const el=document.getElementById("progress"); if(!el) return;
  const total=UPLOAD.totalBytes||0;
  const fileDone=(UPLOAD.files||[]).reduce((a,f)=>a+(f.done||0),0);
  const done=Math.min(fileDone||UPLOAD.doneBytes,total);
  const pct=total?Math.min(100,(done/total*100)).toFixed(1):"0";
  const endAt=UPLOAD.running?Date.now():(UPLOAD.finishedAt||Date.now());
  const elapsed=UPLOAD.startedAt?Math.max(0.1,(endAt-UPLOAD.startedAt)/1000):0;
  const speed=elapsed?done/elapsed:0;
  const speedTxt=speed>0?" \u00b7 "+(speed>=1048576
    ?(speed/1048576).toFixed(2)+" MB/s"
    :(speed/1024).toFixed(0)+" KB/s"):"";
  const eta=UPLOAD.running&&speed>0&&done<total?Math.round((total-done)/speed):0;
  const etaTxt=eta>0?" \u00b7 \u23f3"+upEta(eta):"";
  const finished=!UPLOAD.running&&!UPLOAD.failures.length&&
    UPLOAD.summaryUntil>Date.now();
  let html="";
  if(UPLOAD.running||UPLOAD.failures.length||finished){
    const cur=UPLOAD.cur;
    html+='<div class="up-card">'+
      '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">'+
      '<b>'+(cur?escapeHtml(cur.file.name):(finished?"✅ "+trs("上传完成"):(UPLOAD.failures.length?trs("部分失败"):"")))+'</b>'+
      '<span style="color:var(--muted)">'+pct+'% · '+upSize(done)+" / "+upSize(total)+speedTxt+etaTxt+
      (finished?' · '+(UPLOAD.doneCount||0)+' '+trs("个文件")
              +((UPLOAD.instantCount||0)?' · '+trs("秒传 ")+UPLOAD.instantCount:'')
              :' · '+trs("已完成 ")+(UPLOAD.doneCount||0)+" / "+(UPLOAD.totalCount||0)
                +(UPLOAD.pending.length?' · '+trs("队列 ")+UPLOAD.pending.length:'')
                +((UPLOAD.paused)?' · '+trs("已暂停"):''))+'</span>'+
      '<span style="flex:1"></span>'+
      (finished
        ? '<button class="btn btn-ghost" onclick="upClearSummary()">关闭</button>'
        : (UPLOAD.paused
          ? '<button class="btn btn-ghost" onclick="upResume()">继续全部</button>'
          : '<button class="btn btn-ghost" onclick="upPause()">暂停全部</button>')+
          '<button class="btn btn-ghost" onclick="upCancel()">取消</button>')+
      '</div>'+
      '<div class="up-bar"><div class="up-fill" style="width:'+pct+'%"></div></div>';
    if(UPLOAD.files&&UPLOAD.files.length){
      const shown=UPLOAD.files.slice(0,50);
      html+='<div class="up-files">'+shown.map(f=>{
        const fp=f.file.size?Math.min(100,Math.round((f.done||0)/f.file.size*100)):0;
        const ic=f.status==="done"?"\u2713":f.status==="fail"?"\u00d7":
          f.status==="up"?"\u2191":"\u00b7";
        const cls=f.status==="fail"?" fail":f.status==="up"?" up":"";
        return '<div class="up-file'+cls+'"><span class="up-ic">'+ic+'</span>'+
          '<span class="up-name" title="'+escapeHtml(f.relPath||f.file.name)+'">'+
          escapeHtml(f.file.name)+'</span>'+
          '<span class="up-meta">'+upSize(f.done||0)+' / '+upSize(f.file.size)+
          ' \u00b7 '+fp+'%</span></div>';
      }).join("")+
        (UPLOAD.files.length>shown.length
          ? '<div class="up-more">还有 '+(UPLOAD.files.length-shown.length)+' 个文件…</div>'
          : '')+'</div>';
    }
    html+='</div>';
  }
  if(UPLOAD.failures.length){
    html+='<div class="up-fail" style="margin-top:10px;padding:8px 10px;border:1px solid var(--border);border-radius:8px">'+
      '<div style="display:flex;align-items:center;gap:8px"><b>失败 '+UPLOAD.failures.length+' 个</b>'+
      '<span style="flex:1"></span>'+
      '<button class="btn btn-ghost" onclick="upRetryAll()">全部重试</button>'+
      '<button class="btn btn-ghost" onclick="upClearFailures()">清除</button></div>';
    UPLOAD.failures.forEach((f,i)=>{
      html+='<div style="display:flex;align-items:center;gap:8px;margin-top:6px;font-size:12px">'+
        '<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+
        escapeHtml(f.file.name)+'</span>'+
        '<span style="color:var(--danger,#dc2626)">'+escapeHtml(f.error||"失败")+'</span>'+
        (f.invalid?'<span style="color:var(--subtle);font-size:11px">'+trs("请改名后重新选择")+'</span>':
          '<button class="btn btn-ghost" onclick="upRetry('+i+')">重试</button>')+'</div>';
    });
    html+='</div>';
  }
  el.innerHTML=html;
}
function upPause(){
  UPLOAD.paused=true;
  const cur=UPLOAD.cur;
  if(cur&&cur._kind==="small"&&cur.abort){try{cur.abort.abort()}catch(e){}}
  upRender();
  showToast("已暂停上传","info");
}
function upResume(){UPLOAD.paused=false;upRender();showToast("继续上传","info");}
function upCancel(){
  UPLOAD.cancelled=true;UPLOAD.paused=false;
  if(UPLOAD.cur&&UPLOAD.cur.abort){try{UPLOAD.cur.abort.abort()}catch(e){}}
  if(UPLOAD.cur&&UPLOAD.cur.uid){
    apiPost("abort-upload",{upload_id:UPLOAD.cur.uid}).catch(()=>{});
  }
  UPLOAD.pending=[];
  UPLOAD.failures=[];
  UPLOAD.running=false;
  UPLOAD.cur=null;
  upRender();
  showToast("已取消上传","info");
}
function upRetry(i){
  const f=UPLOAD.failures[i];
  if(!f) return;
  if(f.invalid){showToast(trs("文件名不合法，请改名后重新选择"),"error");return;}
  UPLOAD.failures.splice(i,1);
  f.status="wait";f.error="";f.done=0;f.baseBytes=0;f._reinit=false;
  if(!UPLOAD.files.includes(f)) UPLOAD.files.push(f);
  UPLOAD.pending.push(f);
  UPLOAD.cancelled=false;
  upRender();
  processQueue();
}
function upRetryAll(){
  if(!UPLOAD.failures.length) return;
  const valid=UPLOAD.failures.filter(f=>!f.invalid);
  const bad=UPLOAD.failures.length-valid.length;
  if(!valid.length){
    showToast(trs("文件名不合法，请改名后重新选择"),"error");
    return;
  }
  const n=valid.length;
  for(const f of valid){
    f.status="wait";f.error="";f.done=0;f.baseBytes=0;f._reinit=false;
    if(!UPLOAD.files.includes(f)) UPLOAD.files.push(f);
  }
  UPLOAD.pending.push(...valid);
  UPLOAD.failures=UPLOAD.failures.filter(f=>f.invalid);
  UPLOAD.cancelled=false;
  UPLOAD.paused=false;
  upRender();
  showToast("正在重试 "+n+" 个失败任务","info");
  if(bad) showToast(trs("有文件名不合法，请改名后重新选择"),"error");
  processQueue();
}
function upClearFailures(){UPLOAD.failures=[];upRender();}
async function refreshList(){
  try{
    const r=await fetch(location.pathname+location.search,{cache:"no-store"});
    if(!r.ok) return;
    const doc=new DOMParser().parseFromString(await r.text(),"text/html");
    const nl=doc.getElementById("fileList"), cl=document.getElementById("fileList");
    if(nl&&cl) cl.innerHTML=nl.innerHTML;
    const nt=doc.getElementById("totalInfo"), ct=document.getElementById("totalInfo");
    if(nt&&ct) ct.textContent=nt.textContent;
    const ne=doc.getElementById("emptyState"), ce=document.getElementById("emptyState");
    if(ce&&ne){ ce.outerHTML=ne.outerHTML; }
    else if(ce){ ce.style.display="none"; }
  }catch(_){}
}
async function upCheckpoint(){
  while(UPLOAD.paused&&!UPLOAD.cancelled) await sleep(200);
  if(UPLOAD.cancelled) throw new Error("已取消");
}
function upEta(sec){
  sec=Math.max(1,Math.round(sec));
  const h=Math.floor(sec/3600), m=Math.floor((sec%3600)/60), s=sec%60;
  const mm=(h?String(m).padStart(2,"0"):String(m));
  return (h?h+":":"")+mm+":"+String(s).padStart(2,"0");
}
async function instantTry(item,hash){
  const rel=joinVpath(item.basePath!==undefined?item.basePath:BASE_PATH,
                       item.relPath||item.file.name);
  try{
    const r=await apiPost("instant-upload",{name:item.file.name,rel:rel,
      size:item.file.size,sha256:hash});
    if(r&&r.instant){
      item.done=item.file.size;
      item.status="done";
      UPLOAD.doneBytes+=item.file.size;
      UPLOAD.instantCount=(UPLOAD.instantCount||0)+1;
      upRender();
      qDel(upKey(item.file,item.relPath||item.file.name,
        item.basePath!==undefined?item.basePath:BASE_PATH));
      showToast("秒传完成："+(r.name||item.file.name),"success");
      return true;
    }
  }catch(e){}
  return false;
}
async function uploadSmall(item,knownHash){
  item._kind="small";
  const file=item.file;
  const smallHash=knownHash!==undefined?knownHash:(file.size<=64*1024*1024?await fileHash(file):"");
  let lastErr="上传失败";
  for(let attempt=0;attempt<3;attempt++){
    await upCheckpoint();
    try{
      await new Promise((res,rej)=>{
        const x=new XMLHttpRequest();
        item.abort={abort:()=>x.abort()};
        x.open("POST","/",true);
        const fullRel=joinVpath(item.basePath!==undefined?item.basePath:BASE_PATH,
          item.relPath||file.name);
        x.setRequestHeader("X-Relative-Path",encodeURIComponent(fullRel));
        x.setRequestHeader("X-File-Name",encodeURIComponent(file.name));
        if(smallHash) x.setRequestHeader("X-Content-SHA256",smallHash);
        x.upload.onprogress=e=>{
          if(e.lengthComputable){
            item.done=item.baseBytes+e.loaded;
            UPLOAD.doneBytes=item.done;
            upRender();
          }
        };
        x.onload=()=>{
          item.abort=null;
          if(x.status===200) return res();
          let m="上传失败 (HTTP "+x.status+")";
          try{const j=JSON.parse(x.responseText); if(j&&j.error) m=j.error;}catch(_){}
          rej(new Error(m));
        };
        x.onerror=()=>{item.abort=null;rej(new Error("网络错误"));};
        x.onabort=()=>{item.abort=null;rej(new Error("aborted"));};
        x.send(file);
      });
      return;
    }catch(e){
      if(e.message==="aborted"){
        if(UPLOAD.paused){attempt--;await upCheckpoint();continue;}
        throw new Error("已取消");
      }
      lastErr=e.message||"网络错误";
      if(attempt===2) throw new Error(lastErr);
      showToast("上传失败，正在重试："+lastErr,"error");
      await sleep(700*(attempt+1));
    }
  }
  throw new Error(lastErr);
}
async function fileHash(file){
  /* 大文件不整包读进内存算 hash：并发上传时会把浏览器内存打满。
     8MB 以内仍支持秒传，大文件走普通分片上传。 */
  if(file.size>8*1024*1024||!window.crypto||!crypto.subtle) return "";
  try{
    const buf=await file.arrayBuffer();
    const d=await crypto.subtle.digest("SHA-256",buf);
    return Array.from(new Uint8Array(d)).map(
      b=>b.toString(16).padStart(2,"0")).join("");
  }catch(e){return "";}
}
async function uploadOne(item){
  const file=item.file, relPath=item.relPath||file.name;
  const basePath=item.basePath!==undefined?item.basePath:BASE_PATH;
  item.baseBytes=item.baseBytes||0;
  item.done=item.baseBytes;
  item.status="up";
  const knownHash=await fileHash(file);
  if(knownHash&&file.size<=CHUNK_SIZE){
    if(await instantTry(item,knownHash)) return;
  }
  if(file.size<=CHUNK_SIZE){await uploadSmall(item,knownHash);return;}
  const total=Math.ceil(file.size/CHUNK_SIZE);
  const key=upKey(file,relPath,basePath);
  const store=upLoad();
  let uid=store[key]&&store[key].uid, received=[];
  if(uid){
    try{
      const st=await apiPost("upload-status",{upload_id:uid});
      received=st.received||[];
      if((st.total_chunks||total)!==total) uid=null;
    }catch(e){uid=null;}
  }
  if(!uid){
    const hash=knownHash;
    const init=await apiPost("init-upload",{name:file.name,size:file.size,
      total_chunks:total,chunk_size:CHUNK_SIZE,relative_path:relPath,
      base_path:basePath,hash:hash||""});
    if(init.instant){
      item.done=file.size;item.status="done";
      UPLOAD.doneBytes+=file.size;
      UPLOAD.instantCount=(UPLOAD.instantCount||0)+1;
      upRender();
      showToast("秒传完成：" + file.name,"success");
      qDel(upKey(file,relPath,basePath));
      return;
    }
    uid=init.upload_id;
    store[key]={uid};
    upSave(store);
    qPut(item,uid);
  }
  item.uid=uid;
  received.forEach(i=>{item.baseBytes+=Math.min(CHUNK_SIZE,file.size-i*CHUNK_SIZE)});
  UPLOAD.doneBytes=item.baseBytes;
  item._kind="chunk";
  item.abort=new AbortController();
  async function sendChunk(i){
    const chunk=file.slice(i*CHUNK_SIZE,Math.min((i+1)*CHUNK_SIZE,file.size));
    for(let attempt=0;attempt<5;attempt++){
      await upCheckpoint();
      if(!navigator.onLine) await waitOnline(120000);
      try{
        const r=await fetchT(`/__api__/chunk?upload_id=${uid}&index=${i}`,
          {method:"POST",body:chunk,headers:{"Content-Type":"application/octet-stream"},
           signal:item.abort.signal},120000);
        if(r.ok){item.done=(item.done||item.baseBytes||0)+chunk.size;
          UPLOAD.doneBytes+=chunk.size;upRender();return;}
        if(r.status!==409&&r.status<500) throw new Error("HTTP "+r.status);
      }catch(e){
        if(e.name==="AbortError"){
          if(UPLOAD.paused){
            item.abort=new AbortController();
            await upCheckpoint();
            return sendChunk(i);
          }
          if(UPLOAD.cancelled||item.abort.signal.aborted) throw new Error("已取消");
          /* 超时：继续走下面的重试 */
        }
        if(attempt===4) throw new Error("分片 "+(i+1)+"/"+total+" 失败，可重试续传");
        if(attempt===1) showToast("网络不稳，正在重试第 "+(i+1)+" 片","error");
      }
      await sleep(Math.min(8000,600*Math.pow(2,attempt))+Math.random()*400);
    }
    throw new Error("分片 "+(i+1)+" 失败");
  }
  const todo=[];
  for(let i=0;i<total;i++) if(received.indexOf(i)<0) todo.push(i);
  let cursor=0;
  async function worker(){
    while(true){
      const k=cursor++;
      if(k>=todo.length) return;
      await sendChunk(todo[k]);
      if(!UPLOAD.running) UPLOAD.running=true;
    }
  }
  const workers=[];
  for(let w=0;w<Math.min(UP_PARALLEL,todo.length);w++) workers.push(worker());
  await Promise.all(workers);
  for(let round=0;round<3;round++){
    try{await apiPost("complete-upload",{upload_id:uid,hash:knownHash||""});break;}
    catch(e){
      if((e.status===404||/上传会话不存在/.test(e.message||""))&&!item._reinit){
        item._reinit=true;
        item.baseBytes=0;item.done=0;
        const s0=upLoad();delete s0[key];upSave(s0);
        return uploadOne(item);
      }
      if(round===2) throw e;
      let st;
      try{
        st=await apiPost("upload-status",{upload_id:uid});
      }catch(se){
        if((se.status===404||/上传会话不存在/.test(se.message||""))&&!item._reinit){
          item._reinit=true;
          item.baseBytes=0;item.done=0;
          const s0=upLoad();delete s0[key];upSave(s0);
          return uploadOne(item);
        }
        throw se;
      }
      const have=new Set(st.received||[]);
      const missing=[];
      for(let i=0;i<total;i++) if(!have.has(i)) missing.push(i);
      if(!missing.length) throw e;
      for(const i of missing) await sendChunk(i);
    }
  }
  const s2=upLoad(); delete s2[key]; upSave(s2);
}
async function processQueue(){
  if(UPLOAD.running) return;
  UPLOAD.running=true;
  UPLOAD.cancelled=false;
  upRender();
  while(UPLOAD.pending.length&&!UPLOAD.cancelled){
    await upCheckpoint();
    const item=UPLOAD.pending.shift();
    UPLOAD.cur=item;
    item.status="up";
    upRender();
    try{
      await uploadOne(item);
      item.done=item.file.size;
      item.status="done";
      UPLOAD.doneCount++;
      qDel(upKey(item.file,item.relPath||item.file.name,
        item.basePath!==undefined?item.basePath:BASE_PATH));
    }catch(e){
      if(e.message==="已取消"||UPLOAD.cancelled) break;
      item.error=e.message;
      item.status="fail";
      UPLOAD.failures.push(item);
      showToast(item.file.name+"：" + e.message,"error");
    }
    UPLOAD.cur=null;
    upRender();
  }
  UPLOAD.running=false;
  UPLOAD.cur=null;
  upRender();
  if(!UPLOAD.cancelled&&!UPLOAD.failures.length&&!UPLOAD.pending.length){
    UPLOAD.doneBytes=UPLOAD.totalBytes;
    UPLOAD.finishedAt=Date.now();
    UPLOAD.summaryUntil=UPLOAD.finishedAt+60000;
    upRender();
    showToast("上传完成","success");
    setTimeout(refreshList,400);
  }
}
function upClearSummary(){
  UPLOAD.summaryUntil=0;UPLOAD.totalBytes=0;UPLOAD.doneBytes=0;
  UPLOAD.doneCount=0;UPLOAD.totalCount=0;UPLOAD.instantCount=0;
  UPLOAD.files=[];upRender();
}
function clearResume(){
  try{localStorage.removeItem(UPSTORE)}catch(e){}
  showToast("已清除断点记录","info");
}
async function precreateDirs(items,extra){
  const dirs=new Set(extra||[]);
  for(const it of items){
    const p=(it.relPath||"").replaceAll(String.fromCharCode(92),"/");
    const parts=p.split("/");parts.pop();
    let cur="";
    for(const part of parts){
      if(!part) continue;
      cur=cur?cur+"/"+part:part;
      dirs.add(cur);
    }
  }
  const base=currentDir();
  const arr=[...dirs].filter(Boolean).sort((a,b)=>a.split("/").length-b.split("/").length);
  for(const d of arr){
    const full=base?base+"/"+d:d;
    try{await apiPost("mkdirs",{path:full});}catch(e){}
  }
}
async function uploadZip(file){
  if(!file.name.toLowerCase().endsWith(".zip")){
    showToast("请选择 zip 压缩包","error");return;
  }
  const el=document.getElementById("progress");
  const label=(txt)=>{if(el) el.innerHTML='<div style="margin-top:8px;color:var(--muted)">'+txt+'</div>';};
  label("正在上传压缩包："+escapeHtml(file.name));
  let res;
  try{
    res=await new Promise((res,rej)=>{
      const x=new XMLHttpRequest();
      x.open("POST",BASE_URL,true);
      x.setRequestHeader("X-File-Name",encodeURIComponent(file.name));
      x.upload.onprogress=e=>{
        if(e.lengthComputable) label("正在上传压缩包："+escapeHtml(file.name)+" "+
          (e.loaded/1048576).toFixed(1)+" / "+(e.total/1048576).toFixed(1)+" MB");
      };
      x.onload=()=>{
        if(x.status!==200){let m="上传失败 (HTTP "+x.status+")";
          try{const j=JSON.parse(x.responseText);if(j&&j.error)m=j.error;}catch(_){}
          return rej(new Error(m));}
        try{res(JSON.parse(x.responseText));}catch(_){rej(new Error("响应解析失败"));}
      };
      x.onerror=()=>rej(new Error("网络错误"));
      x.send(file);
    });
  }catch(e){
    if(el) el.innerHTML="";
    showToast(e.message,"error");return;
  }
  label("正在解压…");
  try{
    const dir=decodeURIComponent(location.pathname).split("/").filter(Boolean).join("/");
    const path=(dir?dir+"/":"")+(res.name||file.name);
    const r=await apiPost("unzip",{path:path,remove:true});
    if(el) el.innerHTML="";
    showToast("已解压 "+r.files+" 个文件","success");
    refreshList();
  }catch(e){
    if(el) el.innerHTML="";
    showToast("解压失败："+e.message,"error");
  }
}
async function uploadFiles(files,mode){
  if(!files||!files.length) return;
  const items=[];
  for(const f of files){
    const rel=mode==="dir"?(f.webkitRelativePath||f.name):f.name;
    items.push({file:f,relPath:rel});
  }
  await uploadItems(items,[]);
}
async function uploadItems(items,preDirs){
  preDirs=preDirs||[];
  if(!items.length&&!preDirs.length) return;
  const bad=[];
  for(const it of items){
    if(it.basePath===undefined) it.basePath=BASE_PATH;
    it.done=0;it.status="wait";it.error="";
    const why=badRelReason(joinVpath(it.basePath,it.relPath||it.file.name));
    if(why){it.status="fail";it.error=why;it.invalid=true;bad.push(it);}
    else it.invalid=false;
  }
  if(bad.length){
    for(const it of bad){
      UPLOAD.failures.push(it);
      showToast(it.file.name+"："+it.error,"error");
    }
    items=items.filter(it=>it.status!=="fail");
    if(!items.length&&!preDirs.length){upRender();return;}
  }
  if(UPLOAD.running){
    for(const it of items){
      UPLOAD.pending.push(it);
      UPLOAD.files.push(it);
      qPut(it);
    }
    UPLOAD.totalBytes+=items.reduce((a,it)=>a+it.file.size,0);
    UPLOAD.totalCount=(UPLOAD.totalCount||0)+items.length;
    upRender();
    return;
  }
  UPLOAD.pending=[];
  UPLOAD.failures=bad.slice();
  UPLOAD.files=items.slice();
  UPLOAD.doneBytes=0;
  UPLOAD.totalBytes=0;
  UPLOAD.doneCount=0;
  UPLOAD.totalCount=0;
  UPLOAD.instantCount=0;
  UPLOAD.summaryUntil=0;
  UPLOAD.startedAt=Date.now();
  UPLOAD.cancelled=false;
  UPLOAD.paused=false;
  for(const it of items){
    UPLOAD.pending.push(it);
    UPLOAD.totalBytes+=it.file.size;
    UPLOAD.totalCount++;
    qPut(it);
  }
  const prep=precreateDirs(items,preDirs);
  if(!items.length){
    await prep;
    showToast("已创建空文件夹","success");
    refreshList();
    return;
  }
  upRender();
  processQueue();
}
async function contentSearch(){
  const q=document.getElementById("searchInput").value.trim();
  if(!q){showToast("请输入关键词","error");return;}
  openModal({title:"搜索："+q,
    bodyHtml:'<div style="color:var(--muted);padding:12px 0">正在搜索...</div>',
    showFooter:false,wide:true});
  try{
    const res=await apiPost("search",{q,limit:50});
    const body=document.getElementById("modalBody");
    if(!res.results.length){
      body.innerHTML='<div style="color:var(--muted);padding:12px 0">无结果</div>';return;
    }
    body.innerHTML=res.results.map(r=>
      '<div style="padding:10px 0;border-bottom:1px solid var(--border)">'+
      '<a href="'+r.url+'" target="_blank" style="font-weight:600">'+
      escapeHtml(r.path)+'</a>'+
      '<div style="color:var(--muted);font-family:Consolas,monospace;font-size:12px;margin-top:4px">'+
      escapeHtml(r.snippet)+'</div></div>').join("");
  }catch(e){
    document.getElementById("modalBody").innerHTML=
      '<div style="color:var(--danger);padding:12px 0">'+escapeHtml(e.message)+'</div>';
  }
}
function defaultDeviceName(){
  try{
    const ua=navigator.userAgent||"";
    const os=/Windows/.test(ua)?"Windows":/Mac/.test(ua)?"macOS":
      /Android/.test(ua)?"Android":/iPhone|iPad/.test(ua)?"iOS":"设备";
    const br=ua.indexOf("Edg/")>=0?"Edge":ua.indexOf("Firefox/")>=0?"Firefox":
      ua.indexOf("Chrome/")>=0?"Chrome":ua.indexOf("Safari/")>=0?"Safari":"浏览器";
    return os+" · "+br;
  }catch(e){return "我的设备";}
}
async function renameDevice(){
  const cur=document.body.dataset.device||localStorage.getItem("ls_device_name")||defaultDeviceName();
  const name=prompt("给这台设备起个名字（例如：书房电脑、客厅 iPad）", cur);
  if(name===null) return;
  const n=name.trim().slice(0,32);
  if(!n){showToast("设备名称不能为空","error");return;}
  try{
    await apiPost("device-name",{name:n});
    document.body.dataset.device=n;
    localStorage.setItem("ls_device_name",n);
    const chip=document.getElementById("deviceChip");
    if(chip) chip.textContent=n;
    showToast("设备名称已保存","success");
  }catch(e){showToast(e.message,"error");}
}
(function(){
  try{
    const n=document.body.dataset.device||localStorage.getItem("ls_device_name")||"";
    if(n&&document.getElementById("deviceChip")) document.getElementById("deviceChip").textContent=n;
  }catch(e){}
})();

updateBatchBar();
setTimeout(()=>{qRestore().catch(()=>{})},700);

const VIEW_KEY="lanshare_view";
(function(){
  if(!window.EventSource) return;
  const box=document.createElement("div");
  box.id="liveBox";
  box.innerHTML='<div class="live-title"><span>实时活动</span>'+
    '<span id="liveDot">●</span><span id="liveBadge" class="live-badge" hidden>0</span></div>'+
    '<div id="liveEmpty" style="color:var(--muted);padding:4px 0">暂无活动</div>'+
    '<div id="liveList"></div>';
  document.body.appendChild(box);
  const list=document.getElementById("liveList");
  let count=0,unread=0;
  const badge=document.getElementById("liveBadge");
  badge.onclick=()=>{unread=0;badge.hidden=true;};
  const stamp=()=>{const d=new Date();return d.toTimeString().slice(0,8)};
  const es=new EventSource("/__events__");
  es.onmessage=e=>{
    try{
      const d=JSON.parse(e.data);
      const labels={upload:"上传",share:"分享访问",mkdir:"新建文件夹",
        delete:"删除",rename:"重命名",move:"移动",copy:"复制",device:"设备命名"};
      labels.dav_upload="WebDAV 上传";labels.dav_mkdir="WebDAV 新建";
      labels.dav_delete="WebDAV 删除";labels.dav_move="WebDAV 移动";
      labels.dav_copy="WebDAV 复制";labels.dav_lock="WebDAV 锁定";
      labels.dav_unlock="WebDAV 解锁";
      const label=labels[d.action]||"活动";
      const who=d.name||"";
      const dev=d.device?(" · "+d.device):"";
      const empty=document.getElementById("liveEmpty");
      if(empty) empty.remove();
      const div=document.createElement("div");
      div.className="ev";
      div.innerHTML='<span class="ev-time">'+stamp()+'</span>'+
        "<b>"+label+"</b> "+escapeHtml(who)+
        (dev?'<span style="color:var(--muted);font-size:11px">'+escapeHtml(dev)+"</span>":"")+
        (d.size?" <span style='color:var(--muted)'>"+upSize(d.size)+"</span>":"");
      list.prepend(div);
      unread++;badge.textContent=unread>99?"99+":String(unread);badge.hidden=false;
      if(++count>30&&list.lastChild) list.lastChild.remove();
    }catch(_){}
  };
  es.onerror=()=>{document.getElementById("liveDot").style.color="var(--muted)";
    box.classList.add("live-off");};
  es.onopen=()=>{document.getElementById("liveDot").style.color="var(--success,#059669)";
    box.classList.remove("live-off");};
})();
if(localStorage.getItem(VIEW_KEY)==="grid") document.body.classList.add("grid-view");
(function(){
  const btn=document.createElement("button");
  btn.className="view-toggle"; btn.title="切换网格/列表视图";
  btn.textContent=document.body.classList.contains("grid-view")?"\u2630":"\u25A6";
  btn.onclick=()=>{
    const grid=document.body.classList.toggle("grid-view");
    localStorage.setItem(VIEW_KEY,grid?"grid":"list");
    btn.textContent=grid?"\u2630":"\u25A6";
  };
  document.body.appendChild(btn);
})();
document.addEventListener("keydown",e=>{
  const tag=(document.activeElement||{}).tagName||"";
  if(e.key==="/"&&tag!=="INPUT"&&tag!=="TEXTAREA"&&tag!=="SELECT"){
    const s=document.getElementById("searchInput");
    if(s){e.preventDefault();s.focus();s.select&&s.select();}
  }
  if(e.key==="Escape"){
    const m=document.getElementById("modal");
    if(m&&m.style.display!=="none"&&window.closeModal) closeModal();
  }
});
(function(){
  const banner=document.getElementById("connBanner");
  let fails=0, offlineTimer=null, offlineTries=0;
  function setOff(v){
    v=!!v;
    if(banner){ banner.hidden=!v; banner.classList.toggle("show",v); }
    document.body.classList.toggle("offline",v);
  }
  async function ping(){
    try{
      const r=await fetch("/healthz",{cache:"no-store"});
      if(!r.ok) throw new Error("bad");
      const wasOff=fails>=3;
      fails=0; setOff(false);
      if(wasOff && typeof refreshList==="function"){
        showToast(trs("已重新连接，正在刷新…"),"info");
        refreshList();
      }
    }catch(e){
      fails++;
      if(fails>=3) setOff(true);
    }
  }
  function offlineWatch(){
    clearTimeout(offlineTimer); offlineTries=0;
    const step=async()=>{
      offlineTries++;
      await ping();
      if(offlineTries<6 && fails<3) offlineTimer=setTimeout(step,1500);
    };
    offlineTimer=setTimeout(step,1200);
  }
  window.addEventListener("offline",offlineWatch);
  window.addEventListener("online",()=>{clearTimeout(offlineTimer);setTimeout(ping,600);});
  setInterval(ping,8000);
})();
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(()=>{});
}
</script>
<script>
const I18N=%%I18N_JS%%;
(function(){
  const SKIP=new Set(["SCRIPT","STYLE","TEXTAREA","INPUT","OPTION"]);
  const SKIP_SEL=".file-name,.col-name,.trash-name,.share-path,.share-meta,#searchInput";
  function trText(n){
    const raw=n.nodeValue; const key=raw.trim();
    if(!key||!I18N[key]) return;
    n.nodeValue=raw.replace(key,I18N[key]);
  }
  function trAttrs(el){
    if(!el.getAttribute) return;
    ["placeholder","title","aria-label"].forEach(a=>{
      const v=el.getAttribute(a);
      if(v&&I18N[v.trim()]) el.setAttribute(a,I18N[v.trim()]);
    });
  }
  function walk(node){
    if(node.nodeType===3){ trText(node); return; }
    if(node.nodeType!==1) return;
    if(SKIP.has(node.tagName)||node.matches(SKIP_SEL)) return;
    trAttrs(node);
    node.childNodes.forEach(walk);
  }
  function boot(){
    walk(document.body);
    new MutationObserver(list=>{
      list.forEach(m=>{
        if(m.type==="characterData") trText(m.target);
        else m.addedNodes.forEach(walk);
      });
    }).observe(document.body,{subtree:true,childList:true,characterData:true});
  }
  if(document.readyState==="loading")
    document.addEventListener("DOMContentLoaded",boot);
  else boot();
})();
</script>
</body>
</html>"""


REQUEST_HTML = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%%TITLE%% · LanShare</title>
<link rel="icon" href="/favicon.ico">
<style>%%SHARED_CSS%%
body{display:flex;align-items:center;justify-content:center;min-height:100vh;padding:24px}
.req-card{width:min(560px,100%);background:var(--card);border:1px solid var(--border);
border-radius:24px;padding:34px;box-shadow:var(--shadow-lg)}
.req-brand{display:flex;align-items:center;gap:10px;margin-bottom:22px}
.req-brand .lg{width:38px;height:38px;border-radius:12px;background:url("/__icon__/180") center/cover}
.req-brand b{font-size:18px}
.req-card h1{font-size:26px;margin-bottom:6px;letter-spacing:-.02em}
.req-card .sub{color:var(--muted);font-size:13.5px;margin-bottom:20px}
.req-drop{border:1.5px dashed var(--border-2);border-radius:16px;padding:26px;text-align:center;cursor:pointer;transition:.15s}
.req-drop:hover,.req-drop.on{border-color:var(--primary);background:var(--primary-soft)}
.req-drop .big{font-size:30px;margin-bottom:8px}
.req-drop p{font-size:13.5px;color:var(--muted);margin-top:6px}
.req-list{margin-top:16px;display:flex;flex-direction:column;gap:8px}
.req-row{display:flex;align-items:center;gap:10px;font-size:13px;background:var(--bg-subtle);
border-radius:10px;padding:9px 12px}
.req-row .nm{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.req-row .st{font-size:11.5px;color:var(--muted)}
.req-foot{font-size:11.5px;color:var(--subtle);margin-top:22px;text-align:center}
</style>
</head>
<body>
<div class="req-card">
  <div class="req-brand"><span class="lg"></span><b>LanShare</b></div>
  <h1>%%TITLE%%</h1>
  <div class="sub">文件会保存到：%%PATH%%</div>
  <div class="req-drop" id="drop">
    <div class="big">⬆</div>
    <b>点击选择文件，或拖到这里</b>
    <p>单文件不超过 <b>%%MAX%%</b> MB，可多选</p>
    <input type="file" id="fileInput" multiple hidden>
  </div>
  <div class="req-list" id="list"></div>
  <div class="req-foot">由 LanShare 提供 · 只允许上传，不能浏览或下载其他文件</div>
</div>
<script>
const TOKEN = "%%TOKEN%%";
const MAX_MB = %%MAX%%;
const input = document.getElementById("fileInput");
const drop = document.getElementById("drop");
const list = document.getElementById("list");
function fmt(n){return n>1048576?(n/1048576).toFixed(1)+" MB":n>1024?(n/1024).toFixed(1)+" KB":n+" B";}
drop.addEventListener("click", ()=>input.click());
["dragover","dragenter"].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.add("on");}));
["dragleave","drop"].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.remove("on");}));
drop.addEventListener("drop", e=>{ if(e.dataTransfer.files.length) upload([...e.dataTransfer.files]); });
input.addEventListener("change", ()=>{ if(input.files.length) upload([...input.files]); input.value=""; });
function row(name){
  const el=document.createElement("div"); el.className="req-row";
  el.innerHTML='<span class="nm"></span><span class="st">等待</span>';
  el.querySelector(".nm").textContent=name; list.appendChild(el); return el.querySelector(".st");
}
function upload(files){
  files.forEach(f=>{
    if(f.size>MAX_MB*1048576){ const st=row(f.name); st.textContent="超过大小限制"; return; }
    const st=row(f.name);
    const x=new XMLHttpRequest();
    x.open("POST","/__request__/"+encodeURIComponent(TOKEN)+"/upload");
    x.setRequestHeader("X-File-Name", encodeURIComponent(f.name));
    x.upload.onprogress=e=>{ if(e.lengthComputable) st.textContent=Math.round(e.loaded/e.total*100)+"%"; };
    x.onload=()=>{ if(x.status>=200&&x.status<300){st.textContent="完成";} else {let m="失败"; try{m=JSON.parse(x.responseText).error||m;}catch(_){} st.textContent=m;} };
    x.onerror=()=>{st.textContent="网络错误";};
    x.send(f);
  });
}
</script>
</body>
</html>"""

LOGIN_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#4f46e5">
<title>登录 - LanShare</title>
<style>
%%SHARED_CSS%%
%%AUTH_CSS%%
</style></head><body>
%%LANGSEL_FLOAT%%
<div class="auth-shell">
  <aside class="auth-brand">
    <div class="auth-brand-top">
      <div class="logo">L</div>
      <div class="name">LanShare<span>局域网共享</span></div>
    </div>
    <div class="auth-hero">
      <h2>%%HERO_TITLE%%</h2>
      <p>%%HERO_DESC%%</p>
      <div class="auth-points">
        <span class="auth-point">%%POINT_LAN%%</span>
        <span class="auth-point">%%POINT_DAV%%</span>
        <span class="auth-point">%%POINT_RESUME%%</span>
        <span class="auth-point">%%POINT_LANG%%</span>
      </div>
    </div>
    <div class="auth-copy">LanShare</div>
  </aside>
  <main class="auth-panel">
    <div class="auth-card">
      <div class="auth-mobile-brand"><span class="logo"></span><span>LanShare</span></div>
      <div class="auth-eyebrow">LANSHARE</div>
      <h1>%%TITLE%%</h1>
      <div class="sub">%%SUBTITLE%%</div>
      <div id="logoutNote" class="auth-note" hidden>已退出登录</div>
      <div class="field"><label for="username">%%LABEL_USER%%</label>
        <input id="username" type="text" placeholder="%%PH_USER%%" autocomplete="username"></div>
      <div class="field"><label for="password">%%LABEL_PASS%%</label>
        <input id="password" type="password" placeholder="%%PH_PASS%%" autocomplete="current-password"></div>
      <div class="field"><label for="code" data-i18n="两步验证码（未启用可留空）">两步验证码（未启用可留空）</label>
        <input id="code" type="text" inputmode="numeric" autocomplete="one-time-code" placeholder="123456"></div>
      <div class="remember"><input type="checkbox" id="remember" checked><label for="remember">记住我（7 天）</label></div>
      <button id="loginBtn" onclick="doLogin()">登录</button>
      <div class="err" id="err"></div>
      <div class="auth-hint">忘记密码？在服务器电脑的 LanShare 窗口 → 成员 → 重置密码</div>
      <div class="auth-foot"><span>WebDAV · HTTPS</span><span>v%%VERSION%%</span></div>
    </div>
  </main>
</div>

<script>
if(new URLSearchParams(location.search).get("logout")){
  var n=document.getElementById("logoutNote"); if(n) n.hidden=false;
}
async function doLogin(){
  const u=document.getElementById("username").value.trim();
  const p=document.getElementById("password").value;
  const c=document.getElementById("code").value.trim();
  const r=document.getElementById("remember").checked;
  const err=document.getElementById("err");
  const btn=document.getElementById("loginBtn");
  err.textContent="";
  if(btn){btn.disabled=true;btn.textContent="%%LOGIN_WAIT%%";}
  if(!u||!p){err.textContent="%%ERR_EMPTY%%";return;}
  try{
    const res=await fetch("/__api__/login",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:u,password:p,code:c,remember:r,
        device_key:(function(){try{
      let k=localStorage.getItem("ls_device_key");
      if(!k){k=(crypto.randomUUID?crypto.randomUUID():(Date.now()+"-"+Math.random().toString(36).slice(2)));localStorage.setItem("ls_device_key",k);}
      return k;
    }catch(e){return "";}})(),
        device:(function(){try{
      let n=localStorage.getItem("ls_device_name");
      if(!n){
        const ua=navigator.userAgent||"";
        const os=/Windows/.test(ua)?"Windows 电脑":/Mac/.test(ua)?"Mac":
          /Android/.test(ua)?"Android 手机":/iPhone|iPad/.test(ua)?"iPhone/iPad":"浏览器";
        n=os+" · "+Math.random().toString(36).slice(2,6).toUpperCase();
        localStorage.setItem("ls_device_name",n);
      }
      return n;
    }catch(e){return "";}})()})
    });
    if(res.status===429){
      const j=await res.json().catch(()=>({}));
      err.textContent=j.error||"%%ERR_TOO_MANY%%";
      if(btn){btn.disabled=false;btn.textContent="%%LOGIN_BTN%%";}
      return;
    }
    if(!res.ok){
      const j=await res.json().catch(()=>({}));
      err.textContent=j.error||("登录失败 (HTTP "+res.status+")");
      if(btn){btn.disabled=false;btn.textContent="%%LOGIN_BTN%%";}
      return;
    }
    location.replace("/");
  }catch(e){err.textContent="网络错误，请检查连接后重试";
    if(btn){btn.disabled=false;btn.textContent="%%LOGIN_BTN%%";}}
}
document.getElementById("username").focus();
document.getElementById("password").addEventListener("keydown",e=>{
  if(e.key==="Enter") doLogin();
});
document.getElementById("username").addEventListener("keydown",e=>{
  if(e.key==="Enter") document.getElementById("password").focus();
});
</script></body></html>"""


SETUP_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#4f46e5">
<title>初始化 - LanShare</title>
<style>
%%SHARED_CSS%%
%%AUTH_CSS%%
</style></head><body>
%%LANGSEL_FLOAT%%
<div class="auth-wrap">
<div class="auth-card">
  <div class="auth-icon">
    <svg viewBox="0 0 24 24" width="26" height="26" fill="none"
         stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>
    </svg>
  </div>
  <h1>首次使用</h1>
  <p>请创建管理员账号</p>
  <div class="field"><input id="username" type="text" placeholder="用户名" value="admin"></div>
  <div class="field"><input id="password" type="password" placeholder="密码（至少 6 位）"></div>
  <div class="field"><input id="password2" type="password" placeholder="确认密码"></div>
  <button onclick="doSetup()">创建并登录</button>
  <div class="err" id="err"></div>
</div>
</div>
<script>
async function doSetup(){
  const u=document.getElementById("username").value.trim();
  const p=document.getElementById("password").value;
  const p2=document.getElementById("password2").value;
  const err=document.getElementById("err");
  err.textContent="";
  if(!u||!p){err.textContent="请填写用户名和密码";return;}
  if(p.length<6){err.textContent="密码至少 6 位";return;}
  if(p!==p2){err.textContent="两次密码不一致";return;}
  try{
    const res=await fetch("/__api__/setup",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:u,password:p})
    });
    if(!res.ok){
      const j=await res.json().catch(()=>({}));
      err.textContent=j.error||"创建失败";return;
    }
    const j=await res.json();
    if(j.token){
      location.href="/";
    }else{
      location.reload();
    }
  }catch(e){err.textContent="网络错误";}
}
document.getElementById("password2").addEventListener("keydown",e=>{
  if(e.key==="Enter") doSetup();
});
</script></body></html>"""


SHARE_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>分享 - LanShare</title>
<style>
%%SHARED_CSS%%
%%AUTH_CSS%%
</style></head><body>
%%LANGSEL_FLOAT%%
<div class="auth-wrap">
<div class="auth-card">
  <div class="auth-icon">
    <svg viewBox="0 0 24 24" width="26" height="26" fill="none"
         stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/>
      <path d="m8.59 13.51 6.83 3.98M15.41 6.51l-6.82 3.98"/>
    </svg>
  </div>
  <h1>分享链接</h1>
  <p>%%SUBTITLE%%</p>
  <div class="field"><input id="password" type="password" placeholder="请输入访问密码"></div>
  <button onclick="doOpen()">访问</button>
  <div class="err" id="err"></div>
</div>
</div>
<script>
async function doOpen(){
  const pwd=document.getElementById("password").value;
  const err=document.getElementById("err");err.textContent="";
  try{
    const res=await fetch(location.pathname.replace(/[/]?$/,"") + "/login",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({password:pwd})
    });
    if(!res.ok){err.textContent="密码错误";return;}
    location.href=location.pathname;
  }catch(e){err.textContent="网络错误";}
}
document.getElementById("password").addEventListener("keydown",e=>{
  if(e.key==="Enter") doOpen();
});
</script></body></html>"""


PREVIEW_HTML = """<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#f4f4f5;--text:#18181b;--muted:#71717a}
@media (prefers-color-scheme:dark){:root{--bg:#09090b;--text:#fafafa;--muted:#a1a1aa}}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%}
body{font-family:-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
background:var(--bg);color:var(--text);display:flex;align-items:center;justify-content:center;
overflow:auto}
img,video{max-width:100%;max-height:100vh;display:block}
audio{width:90%;max-width:480px}
pre{width:100%;height:100vh;overflow:auto;padding:20px;
font-family:"SF Mono",Consolas,"Courier New",monospace;font-size:13px;line-height:1.65;
white-space:pre-wrap;word-break:break-word}
.empty{text-align:center;color:var(--muted);font-size:14px;padding:40px}
</style></head><body>%%BODY%%</body></html>"""


ADMIN_HTML = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="%%THEME%%">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#4f46e5">
<title>LanShare 管理</title>
<style>
%%SHARED_CSS%%
body{padding:0}
.topbar{display:flex;align-items:center;gap:12px;padding:14px 24px;
border-bottom:1px solid var(--border);background:var(--card);position:sticky;top:0;z-index:10;
backdrop-filter:saturate(180%) blur(12px)}
.topbar .brand{font-weight:600;font-size:16px;display:flex;align-items:center;gap:8px;flex:1}
.topbar .logo{width:28px;height:28px;border-radius:8px;
background:linear-gradient(135deg,var(--primary),var(--primary-h));
display:flex;align-items:center;justify-content:center;color:#fff}
.container{max-width:1120px;margin:0 auto;padding:24px}
.alert-badge{display:inline-flex;align-items:center;justify-content:center;min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:var(--danger);color:#fff;font-size:11px;font-weight:600;cursor:pointer}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--border);margin-bottom:24px}
.tab{padding:10px 16px;border:none;background:transparent;color:var(--muted);
font-size:14px;font-weight:500;cursor:pointer;border-bottom:2px solid transparent;
margin-bottom:-1px;transition:all .15s;font-family:inherit}
.tab:hover{color:var(--text)}
.tab.active{color:var(--primary);border-bottom-color:var(--primary)}
.panel{display:none}
.panel.active{display:block}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;
padding:20px;margin-bottom:16px;box-shadow:var(--shadow-sm)}
.card h2{font-size:15px;font-weight:600;margin-bottom:14px}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.form-item{display:flex;flex-direction:column;gap:6px}
.form-item label{font-size:12.5px;color:var(--muted);font-weight:500}
.toggle-row{display:flex;flex-wrap:wrap;gap:14px;margin-top:12px}
.toggle-row label{display:flex;align-items:center;gap:6px;font-size:13.5px;
cursor:pointer;color:var(--text)}
.toggle-row input{accent-color:var(--primary)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{padding:10px 8px;text-align:left;border-bottom:1px solid var(--border)}
th{font-size:12px;color:var(--muted);font-weight:500;text-transform:uppercase;
letter-spacing:.04em}
tr:last-child td{border-bottom:none}
.role-badge{display:inline-block;padding:2px 8px;border-radius:12px;font-size:11.5px;
font-weight:600}
.role-admin{background:var(--primary-soft);color:var(--primary)}
.role-viewer{background:var(--bg-subtle);color:var(--muted)}
.log-list{font-family:Consolas,monospace;font-size:12px;line-height:1.6;
max-height:500px;overflow:auto;background:var(--bg-subtle);border-radius:10px;padding:12px}
.log-line{padding:2px 0;white-space:pre-wrap;word-break:break-word}
.log-line .time{color:var(--muted)}
.log-line .ip{color:var(--primary)}
.log-line .action{color:var(--warning);font-weight:600}
.share-row{display:flex;justify-content:space-between;align-items:center;gap:12px;
padding:10px 0;border-bottom:1px solid var(--border)}
.share-row:last-child{border-bottom:none}
.share-info{flex:1;min-width:0}
.share-path{font-weight:500;margin-bottom:2px;white-space:nowrap;overflow:hidden;
text-overflow:ellipsis}
.share-meta{color:var(--muted);font-size:12px}

@media (max-width:820px){
  .container{padding:14px}
  .topbar{padding:10px 12px;gap:8px}
  .topbar .brand{font-size:14px;flex:0 0 auto}
  .topbar .brand > span:not(.logo){display:none}
  .topbar{gap:6px}
  .topbar .btn{padding:6px 8px;font-size:12px}
  .tabs{flex-wrap:wrap;overflow:visible;white-space:normal;margin-bottom:16px;gap:0}
  .tab{padding:9px 12px;font-size:13px}
  .card{padding:14px}
  .grid,.form-row{display:flex;flex-direction:column;gap:8px}
  .grid > *,.form-row > *{width:100%!important}
  table{display:block;overflow-x:auto;white-space:nowrap}
  input,select,button{font-size:14px}
}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <span class="logo">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none"
           stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>
      </svg>
    </span>
    <span>管理后台</span>
    <span class="alert-badge" id="alertBadge" hidden onclick="showAlerts()"></span>
  </div>
  <a class="btn btn-ghost" href="/">← 返回文件</a>
  <a class="btn btn-ghost" href="/manual" target="_blank">使用说明书</a>
  %%LANGSEL%%
  <button class="btn btn-ghost" id="themeBtn">🌙</button>
  <button class="btn btn-ghost" onclick="logout()">退出</button>
</div>

<div class="container">
  <div class="tabs">
    <button class="tab active" data-tab="users">用户管理</button>
    <button class="tab" data-tab="sessions">登录会话</button><button class="tab" data-tab="devices">设备准入</button>
    <button class="tab" data-tab="requests">文件请求箱</button>
    <button class="tab" data-tab="shares">分享链接</button>
    <button class="tab" data-tab="trash">回收站</button>
    <button class="tab" data-tab="audit">审计日志</button>
    <button class="tab" data-tab="info">服务信息</button>
  </div>

  <!-- 用户管理 -->
  <div class="panel active" id="panel-users">
    <div class="card">
      <h2>添加用户</h2>
      <div class="form-grid">
        <div class="form-item"><label>用户名</label>
          <input id="newUser" type="text" placeholder="alice"></div>
        <div class="form-item"><label>密码</label>
          <input id="newPwd" type="password" placeholder="至少 6 位"></div>
        <div class="form-item"><label>角色</label>
          <select id="newRole">
            <option value="viewer">只读 (viewer)</option>
            <option value="editor">可读写 (editor)</option>
            <option value="admin">管理员 (admin)</option>
          </select></div>
      </div>
      <div style="margin-top:14px">
        <button class="btn btn-primary" onclick="addUser()">添加用户</button>
      </div>
    </div>
    <div class="card" id="twofaCard">
      <h2 data-i18n="我的两步验证">我的两步验证</h2>
      <p class="muted" style="margin:6px 0 14px" data-i18n="为当前管理员账号绑定 TOTP 动态码（Google Authenticator / Microsoft Authenticator）。">为当前管理员账号绑定 TOTP 动态码（Google Authenticator / Microsoft Authenticator）。</p>
      <p><span data-i18n="状态">状态</span>: <b id="twofaState">-</b></p>
      <div id="twofaSetupBox" style="display:none;margin:12px 0">
        <p class="muted" data-i18n="请用验证器导入下面密钥或 URI，然后输入 6 位动态码启用。">请用验证器导入下面密钥或 URI，然后输入 6 位动态码启用。</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin:8px 0">
          <input id="twofaSecret" readonly style="flex:1;min-width:240px">
          <button class="btn btn-ghost" onclick="copyText(document.getElementById('twofaSecret').value)" data-i18n="复制密钥">复制密钥</button>
        </div>
        <input id="twofaUri" readonly style="width:100%;margin-bottom:8px">
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <button class="btn btn-ghost" id="twofaSetupBtn" onclick="setup2fa()" data-i18n="生成密钥">生成密钥</button>
        <input id="twofaCode" type="text" inputmode="numeric" placeholder="123456" style="width:140px">
        <button class="btn btn-primary" id="twofaEnableBtn" onclick="enable2fa()" data-i18n="启用">启用</button>
        <button class="btn btn-ghost" id="twofaDisableBtn" onclick="disable2fa()" data-i18n="停用">停用</button>
      </div>
    </div>
    <div class="card">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <h2 style="margin:0">用户列表
          <span id="userCount" style="font-weight:400;font-size:12px;
                color:var(--muted);margin-left:6px"></span></h2>
        <div style="flex:1"></div>
        <input id="userSearch" type="text" placeholder="搜索用户名…"
               style="width:200px" oninput="loadUsers()">
      </div>
      <table id="userTable">
        <thead><tr><th>ID</th><th>用户名</th><th>角色</th><th>配额</th><th>创建时间</th>
          <th>操作</th></tr></thead>
        <tbody></tbody>
      </table>
    </div>
    <div class="card">
      <h2>权限矩阵</h2>
      <table>
        <thead><tr><th>角色</th><th>浏览/下载</th><th>上传</th><th>改名/删除</th><th>分享</th><th>用户管理</th></tr></thead>
        <tbody>
          <tr><td>只读 (viewer)</td><td>✓</td><td>—</td><td>—</td><td>✓</td><td>—</td></tr>
          <tr><td>可读写 (editor)</td><td>✓</td><td>✓</td><td>✓</td><td>✓</td><td>—</td></tr>
          <tr><td>管理员 (admin)</td><td>✓</td><td>✓</td><td>✓</td><td>✓</td><td>✓</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- 分享 -->
  <div class="panel" id="panel-shares">
    <div class="card">
      <h2>分享链接</h2>
      <div id="shareList" style="color:var(--muted);padding:20px 0">加载中...</div>
    </div>
  </div>

  <!-- 登录会话 -->
  <div class="panel" id="panel-devices">
    <div class="card">
      <div style="display:flex;align-items:center;gap:12px">
        <h2 style="flex:1">设备准入</h2>
        <button class="btn btn-ghost" onclick="loadDevices()">刷新</button>
      </div>
      <p class="muted" style="margin:6px 0 14px">默认关闭。开启后，新设备首次登录需要管理员在这里批准；管理员自己的设备始终放行。</p>
      <div id="deviceList"></div>
    </div>
  </div>

  <div class="panel" id="panel-requests">
    <div class="card">
      <h2>文件请求箱</h2>
      <p class="muted" style="margin:6px 0 14px">生成一个只允许上传的链接。对方无需账号，只能向指定目录投递文件，不能浏览或下载。</p>
      <div class="form-grid">
        <div class="form-item"><label>目标目录</label>
          <input id="reqPath" placeholder="/资料/收集箱 或留空为根目录"></div>
        <div class="form-item"><label>标题</label>
          <input id="reqTitle" placeholder="例如：季度报告收集"></div>
        <div class="form-item"><label>有效期（小时，0=永久）</label>
          <input id="reqTtl" type="number" value="24"></div>
        <div class="form-item"><label>单文件上限 MB</label>
          <input id="reqMax" type="number" value="2048"></div>
      </div>
      <div style="margin-top:14px"><button class="btn btn-primary" onclick="createRequest()">生成请求链接</button></div>
    </div>
    <div class="card">
      <div style="display:flex;align-items:center;gap:10px">
        <h2 style="margin:0">已生成的请求箱</h2><div style="flex:1"></div>
        <button class="btn btn-ghost" onclick="loadRequests()">刷新</button>
      </div>
      <div id="requestList" style="color:var(--muted);padding:16px 0">加载中...</div>
    </div>
  </div>

<div class="panel" id="panel-sessions">
    <div class="card">
      <div style="display:flex;align-items:center;gap:10px">
        <h2 style="margin:0">登录会话
          <span id="sessStats" style="font-weight:400;font-size:12px;
                color:var(--muted);margin-left:6px"></span></h2>
        <div style="flex:1"></div>
        <button class="btn btn-ghost" onclick="revokeAllSessions()">全部下线</button>
        <button class="btn btn-ghost" onclick="loadSessions()">刷新</button>
      </div>
      <div class="log-list" id="sessList">加载中...</div>
    </div>
  </div>

  <!-- 回收站 -->
  <div class="panel" id="panel-trash">
    <div class="card">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <h2 style="margin:0">回收站
          <span id="trashStats" style="font-weight:400;font-size:12px;
                color:var(--muted);margin-left:6px"></span></h2>
        <div style="flex:1"></div>
        <select id="adminTrashDev" onchange="adminTrashFilter(this.value)"
                style="width:auto;min-width:130px"><option value="">全部设备</option></select>
        <button class="btn btn-ghost" onclick="loadTrash()">刷新</button>
        <button class="btn btn-danger" onclick="emptyTrash()">清空</button>
      </div>
      <div class="trash-list" id="trashList">加载中...</div>
    </div>
  </div>

  <!-- 审计 -->
  <div class="panel" id="panel-audit">
    <div class="card">
      <div style="display:flex;align-items:center;gap:10px">
        <h2 style="margin:0">审计日志</h2>
        <select id="auditKind" class="btn btn-ghost" onchange="AUDIT_PAGE=0;loadAudit()" style="margin-left:10px">
          <option value="">全部记录</option>
          <option value="file">只看文件操作</option>
        </select>
        <div style="flex:1"></div>
        <button class="btn btn-ghost" onclick="verifyAudit()">验证审计链</button>
        <a class="btn btn-ghost" href="/__api__/admin/audit/export">导出 CSV</a>
        <button class="btn btn-ghost" onclick="loadAudit()">刷新</button>
      </div>
      <div id="auditStats" style="margin:14px 0"></div>
      <div class="log-list" id="auditList">加载中...</div>
<div class="share-pager" style="margin-top:10px">
  <button class="btn btn-ghost" id="auditPrev" onclick="auditPage(-1)">上一页</button>
  <span id="auditPager"></span>
  <button class="btn btn-ghost" id="auditNext" onclick="auditPage(1)">下一页</button>
</div>
    </div>
  </div>

  <!-- info panel -->
  <div class="panel" id="panel-info">
    <div class="card">
      <h2>服务信息</h2>
      <div id="infoContent">加载中...</div>
    </div>
    <div class="card" style="margin-top:16px">
      <h2 style="display:flex;justify-content:space-between;align-items:center">
        <span data-i18n="WebDAV 锁">WebDAV 锁</span>
        <button class="btn btn-ghost btn-xs" onclick="loadDavLocks()">刷新</button>
      </h2>
      <div id="davLocks" style="color:var(--muted)">暂无锁。</div>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const CURRENT_THEME = localStorage.getItem("lanshare_theme") || "%%THEME%%";
document.documentElement.setAttribute("data-theme", CURRENT_THEME);
document.getElementById("themeBtn").textContent = CURRENT_THEME === "dark" ? "☀️" : "🌙";
document.getElementById("themeBtn").addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme");
  const nxt = cur === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", nxt);
  localStorage.setItem("lanshare_theme", nxt);
  document.getElementById("themeBtn").textContent = nxt === "dark" ? "☀️" : "🌙";
});

function escapeHtml(s){const d=document.createElement("div");d.textContent=s;return d.innerHTML}
function showToast(m,t="info"){const x=document.getElementById("toast");
x.textContent=m;x.className="toast show "+t;clearTimeout(showToast._t);
showToast._t=setTimeout(()=>x.classList.remove("show"),2400)}
async function api(method,route,data){
  const opt={method,headers:{"Content-Type":"application/json"}};
  if(data) opt.body=JSON.stringify(data);
  const r=await fetch("/__api__/"+route,opt);
  if(r.status===401){location.href="/";throw new Error("登录已过期");}
  const j=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(j.error||("HTTP "+r.status));
  return j;
}
function trs(s){try{return (typeof I18N!=="undefined"&&I18N[s])||s}catch(e){return s}}
setTimeout(()=>{if(document.getElementById("twofaState"))load2fa()},300);
document.querySelectorAll(".tab").forEach(tab=>tab.addEventListener("click",()=>{
  document.querySelectorAll(".tab").forEach(t=>t.classList.remove("active"));
  document.querySelectorAll(".panel").forEach(p=>p.classList.remove("active"));
  tab.classList.add("active");
  document.getElementById("panel-"+tab.dataset.tab).classList.add("active");
  loadTab(tab.dataset.tab);
}));


async function load2fa(){
  const st=document.getElementById("twofaState"); if(!st) return;
  try{
    const r=await api("GET","admin/2fa/state");
    st.textContent = r.enabled ? trs("已启用") : trs("未启用");
    document.getElementById("twofaDisableBtn").style.display = r.enabled ? "" : "none";
    document.getElementById("twofaEnableBtn").style.display = r.enabled ? "none" : "";
    document.getElementById("twofaSetupBtn").style.display = r.enabled ? "none" : "";
  }catch(e){ st.textContent = e.message; }
}
async function setup2fa(){
  try{
    const r=await api("POST","admin/2fa/setup",{});
    document.getElementById("twofaSecret").value=r.secret||"";
    document.getElementById("twofaUri").value=r.uri||"";
    document.getElementById("twofaSetupBox").style.display="";
    showToast(trs("密钥已生成，请在验证器中导入"),"ok");
  }catch(e){ showToast(e.message,"error"); }
}
async function enable2fa(){
  const code=document.getElementById("twofaCode").value.trim();
  if(!code) return showToast(trs("请输入 6 位动态码"),"error");
  try{
    await api("POST","admin/2fa/enable",{code});
    showToast(trs("两步验证已启用"),"ok");
    document.getElementById("twofaCode").value="";
    load2fa();
  }catch(e){ showToast(e.message,"error"); }
}
async function disable2fa(){
  const code=document.getElementById("twofaCode").value.trim();
  if(!code) return showToast(trs("停用前请输入当前动态码"),"error");
  if(!confirm(trs("确定停用两步验证？"))) return;
  try{
    await api("POST","admin/2fa/disable",{code});
    showToast(trs("两步验证已停用"),"ok");
    document.getElementById("twofaCode").value="";
    load2fa();
  }catch(e){ showToast(e.message,"error"); }
}

async function loadRequests(){
  const box=document.getElementById("requestList"); if(!box) return;
  try{
    const res=await api("GET","requests");
    const items=res.requests||[];
    if(!items.length){ box.innerHTML='<div class="muted" style="padding:12px 0">暂无请求链接</div>'; return; }
    box.innerHTML=items.map(it=>{
      const exp=it.expires?new Date(it.expires*1000).toLocaleString():"永久";
      const link=location.origin+"/__request__/"+encodeURIComponent(it.token);
      return '<div class="share-row">'
        +'<div class="share-main"><div class="share-name">'+escapeHtml(it.title||it.path||"请求箱")+'</div>'
        +'<div class="share-meta">/'+escapeHtml(it.path||"")+' · '+it.uploads+' 次上传 · '+exp+'</div></div>'
        +'<div class="share-acts"><button class="btn btn-ghost btn-xs" data-token="'+it.token+'" onclick="copyRequest(this.dataset.token)">复制链接</button>'
        +' <button class="btn btn-ghost btn-xs" data-token="'+it.token+'" onclick="delRequest(this.dataset.token)">删除</button></div></div>';
    }).join("");
  }catch(e){ box.innerHTML='<div class="muted">加载失败：'+escapeHtml(e.message||e)+'</div>'; }
}
async function createRequest(){
  const path=document.getElementById("reqPath").value.trim();
  const title=document.getElementById("reqTitle").value.trim();
  const ttl=Number(document.getElementById("reqTtl").value||0);
  const max=Number(document.getElementById("reqMax").value||2048);
  try{
    const res=await api("POST","requests/create",{path,title,ttl_hours:ttl,max_mb:max});
    const link=location.origin+"/__request__/"+encodeURIComponent(res.request.token);
    prompt("请求链接已生成，复制发给对方：",link);
    loadRequests();
  }catch(e){ alert(e.message||String(e)); }
}
function copyRequest(token){
  const link=location.origin+"/__request__/"+encodeURIComponent(token);
  navigator.clipboard?.writeText(link).then(()=>alert("已复制："+String.fromCharCode(10)+link)).catch(()=>prompt("复制链接：",link));
}
async function delRequest(token){
  if(!confirm("确定删除这个请求链接？已上传的文件不会被删除。")) return;
  try{ await api("DELETE","requests/"+encodeURIComponent(token)); loadRequests(); }
  catch(e){ alert(e.message||String(e)); }
}

async function loadAlerts(){
  try{
    const res=await api("GET","alerts");
    const n=(res.alerts||[]).length + (res.pending_devices||0);
    const el=document.getElementById("alertBadge");
    if(el){ el.hidden = n<=0; el.textContent=String(n); el.dataset.alerts=JSON.stringify(res.alerts||[]); el.dataset.pending=String(res.pending_devices||0); }
  }catch(e){}
}
function showAlerts(){
  const el=document.getElementById("alertBadge");
  let items=[]; try{items=JSON.parse(el.dataset.alerts||"[]");}catch(e){}
  const pending=Number(el.dataset.pending||0);
  if(pending) items.unshift("有 "+pending+" 台设备等待批准（设备准入）");
  alert(items.length?items.join(String.fromCharCode(10)):"暂无告警");
}

async function loadDevices(){
  const box=document.getElementById("deviceList");
  if(!box) return;
  box.textContent="加载中…";
  try{
    const res=await api("GET","admin/devices");
    const items=res.devices||[];
    if(!items.length){box.innerHTML='<p class="muted">暂无设备记录</p>';return;}
    box.innerHTML=items.map(it=>{
      const when=new Date(it.created_at*1000).toLocaleString();
      const st=it.status==="approved"?'<span style="color:var(--success,#059669)">已批准</span>'
        :it.status==="rejected"?'<span style="color:var(--danger,#dc2626)">已拒绝</span>'
        :'<b>待批准</b>';
      const acts=it.status==="approved"
        ? '<button class="btn btn-ghost" data-id="'+it.id+'" data-act="reject" onclick="setDeviceStatus(Number(this.dataset.id),this.dataset.act)">移除</button>'
        : '<button class="btn" data-id="'+it.id+'" data-act="approve" onclick="setDeviceStatus(Number(this.dataset.id),this.dataset.act)">批准</button>'
          +' <button class="btn btn-ghost" data-id="'+it.id+'" data-act="reject" onclick="setDeviceStatus(Number(this.dataset.id),this.dataset.act)">拒绝</button>';
      return '<div class="share-row"><div class="share-info">'
        +'<div class="share-path">'+escapeHtml(it.username||"")+' · '+escapeHtml(it.name||"未命名设备")+'</div>'
        +'<div class="share-meta">'+st+' · '+when+'</div></div>'
        +'<div>'+acts+'</div></div>';
    }).join("");
  }catch(e){box.textContent="加载失败："+e.message;}
}
async function setDeviceStatus(id,action){
  try{
    await api("POST","admin/devices/"+id,{action});
    showToast(action==="approve"?"已批准设备":"已拒绝设备");
    loadDevices();
  }catch(e){showToast(e.message,"error");}
}
async function loadSessions(){
  try{
    const res=await api("GET","admin/sessions");
    const items=res.sessions||[];
    const now=Date.now()/1000;
    const isOn=it=>it.expires_at>now&&(now-(it.last_seen||0))<120;
    const onlineN=items.filter(isOn).length;
    document.getElementById("sessStats").textContent =
      items.length+" 个会话 · "+onlineN+" 在线";
    document.getElementById("sessList").innerHTML = items.length
      ? items.map(it=>{
          const exp=new Date(it.expires_at*1000).toLocaleString();
          const dev=it.device?escapeHtml(it.device)+' · ':'';
          const mins=Math.max(0,Math.floor((now-(it.last_seen||0))/60));
          const seen=isOn(it)?'<span style="color:var(--success,#059669)">● 在线</span>'
            :'最近活跃 '+(mins<1?'刚刚':mins+' 分钟前');
          return '<div class="trash-row"><div class="grow"><b>'+
            escapeHtml(it.username)+'</b>'+(it.current?' <span class="mbadge">当前</span>':'')+
            '<div class="meta">'+dev+escapeHtml(it.ip||"-")+' · '+seen+
            ' · 登录于 '+escapeHtml(it.created_at||"-")+' · 过期 '+exp+'</div></div>'+
            (it.current?'':'<button class="btn btn-ghost" data-hash="'+
              it.token_hash+'" onclick="revokeSession(this.dataset.hash)">踢下线</button>')+'</div>';
        }).join("")
      : '<div style="color:var(--muted);padding:16px 0">没有在线会话</div>';
  }catch(e){showToast(e.message,"error");}
}
async function revokeSession(hash){
  if(!confirm("让这个会话立即下线？")) return;
  try{ await api("DELETE","admin/sessions/"+hash); loadSessions(); }
  catch(e){showToast(e.message,"error");}
}
async function revokeAllSessions(){
  if(!confirm("让其他所有会话立即下线？当前会话会保留。")) return;
  try{
    const res=await api("POST","admin/sessions/revoke-all",{});
    showToast("已下线 "+(res.removed||0)+" 个会话","ok");
    loadSessions();
  }catch(e){showToast(e.message,"error");}
}
async function loadUsers(){
  try{
    const res=await api("GET","admin/users");
    const q=(document.getElementById("userSearch").value||"").trim().toLowerCase();
    const users=(res.users||[]).filter(u=>!q||u.username.toLowerCase().includes(q));
    document.getElementById("userCount").textContent = users.length+" 个账号";
    const tbody=document.querySelector("#userTable tbody");
    tbody.innerHTML=users.map(u=>{
      const roleSel='<select onchange="changeRole('+u.id+',this.value)">'+
        '<option value="viewer"'+(u.role==="viewer"?" selected":"")+'>viewer</option>'+
        '<option value="editor"'+(u.role==="editor"?" selected":"")+'>editor</option>'+
'<option value="admin"'+(u.role==="admin"?" selected":"")+'>admin</option>'+
        '</select>';
      const usedMb=(u.used||0)/1048576;
      const quotaMb=u.quota_mb||0;
      const qText=quotaMb>0
        ? usedMb.toFixed(1)+' / '+quotaMb+' MB'
        : (usedMb>0 ? usedMb.toFixed(1)+' MB / 不限' : '不限');
      return '<tr><td>'+u.id+'</td>'+
        '<td><b>'+escapeHtml(u.username)+'</b></td>'+
        '<td>'+roleSel+'</td>'+
        '<td class="quota-cell">'+qText+'<br><button class="btn btn-ghost btn-xs" data-id="'+u.id+
          '" onclick="setQuotaUser(Number(this.dataset.id))">设配额</button></td>'+
        '<td>'+escapeHtml(u.created_at)+'</td>'+
        '<td><button class="btn btn-ghost" data-id="'+u.id+
          '" data-name="'+escapeHtml(u.username)+'" '+
          'onclick="renameUser(Number(this.dataset.id),this.dataset.name)">重命名</button> '+
        '<button class="btn btn-ghost" data-id="'+u.id+
          '" data-name="'+escapeHtml(u.username)+'" '+
          'onclick="resetUser(Number(this.dataset.id),this.dataset.name)">重置密码</button> '+
        '<button class="btn btn-danger" data-id="'+u.id+
          '" data-name="'+escapeHtml(u.username)+'" '+
          'onclick="delUser(Number(this.dataset.id),this.dataset.name)">删除</button></td></tr>';
    }).join("") || '<tr><td colspan="6" style="text-align:center;color:var(--muted)">暂无用户</td></tr>';
  }catch(e){showToast(e.message,"error");}
}
async function renameUser(id,name){
  const v=prompt("新的用户名",name); if(!v||v===name) return;
  try{await api("POST","admin/users/"+id+"/name",{name:v});
    showToast("已重命名","success"); loadUsers();}
  catch(e){showToast(e.message,"error");}
}
async function resetUser(id,name){
  const v=prompt("为 "+name+" 设置新密码（至少 6 位）");
  if(!v) return;
  try{await api("POST","admin/users/"+id+"/password",{password:v});
    showToast("密码已重置，该用户需重新登录","success"); loadUsers();}
  catch(e){showToast(e.message,"error");}
}
async function addUser(){
  const u=document.getElementById("newUser").value.trim();
  const p=document.getElementById("newPwd").value;
  const r=document.getElementById("newRole").value;
  if(!u||!p){showToast("请填写用户名和密码","error");return;}
  if(p.length<6){showToast("密码至少 6 位","error");return;}
  try{
    await api("POST","admin/users",{username:u,password:p,role:r});
    document.getElementById("newUser").value="";
    document.getElementById("newPwd").value="";
    showToast("已添加","success");loadUsers();
  }catch(e){showToast(e.message,"error");}
}
async function delUser(id,name){
  if(!confirm("确定删除用户 "+name+"？该用户所有会话将失效。")) return;
  try{await api("DELETE","admin/users/"+id);showToast("已删除","success");loadUsers();}
  catch(e){showToast(e.message,"error");}
}
async function setQuotaUser(id){
  const v = prompt("配额（MB，0 = 不限）");
  if(v === null) return;
  const n = parseInt(v, 10);
  if(isNaN(n) || n < 0){ showToast("请输入数字", "error"); return; }
  try{
    await api("POST", "admin/users/"+id+"/quota", {quota_mb:n});
    showToast("已保存", "ok");
    loadUsers();
  }catch(e){ showToast(e.message, "error"); }
}

async function changeRole(id,role){
  try{await api("POST","admin/users/"+id+"/role",{role});showToast("已更新","success");loadUsers();}
  catch(e){showToast(e.message,"error");}
}

async function loadShares(){
  try{
    const res=await api("GET","admin/shares");
    window.__shareBase=res.base_url||location.origin;
    const el=document.getElementById("shareList");
    if(!res.shares.length){el.textContent="暂无分享链接";return;}
    el.innerHTML=res.shares.map(s=>{
      const remain=s.max_downloads>0?(s.max_downloads-s.downloads):"∞";
      const remainV=s.max_views>0?(s.max_views-(s.views||0)):"∞";
      const exp=s.expires>0?new Date(s.expires*1000).toLocaleString():"永久";
      return '<div class="share-row"><div class="share-info">'+
        '<div class="share-path">'+escapeHtml(s.path)+'</div>'+
        '<div class="share-meta">'+(s.allow==="lan"?"仅内网 · ":
          s.allow==="ip"?"指定 IP · ":"")+'创建者 '+escapeHtml(s.owner||"-")+
        ' · 过期 '+exp+' · 剩余下载 '+remain+' 次 · 剩余查看 '+remainV+' 次 · '+
        (s.has_password?'🔒 加密':'公开')+
        (s.last_at?' · 最近访问 '+new Date(s.last_at*1000).toLocaleString()+
          '（'+(s.last_ip||"-")+'，共 '+(s.accesses||0)+' 次）':' · 尚未访问')+
        '</div></div>'+
        '<button class="btn btn-ghost" data-token="'+escapeHtml(s.token)+'" '+
        'onclick="copyShare(this.dataset.token)">复制</button>'+
        '<a class="btn btn-ghost" href="/__share__/'+encodeURIComponent(s.token)+'/poster.png" '+
        'download>海报</a>'+
        '<button class="btn btn-danger" data-token="'+escapeHtml(s.token)+'" '+
        'onclick="delShare(this.dataset.token)">删除</button></div>';
    }).join("");
  }catch(e){showToast(e.message,"error");}
}
function copyShare(token){
  const url=(window.__shareBase||location.origin)+"/__share__/"+token+"/";
  navigator.clipboard.writeText(url).then(()=>showToast("已复制","success"))
    .catch(()=>prompt("复制链接",url));
}
async function delShare(token){
  if(!confirm("确定删除此分享？")) return;
  try{await api("DELETE","admin/shares/"+token);showToast("已删除","success");loadShares();}
  catch(e){showToast(e.message,"error");}
}

async function loadAuditStats(){
  try{
    const res=await api("GET","admin/stats?days=7");
    const days=res.days||[];
    const max=Math.max(1,...days.map(d=>d.total));
    const bars=days.map(d=>{
      const p=Math.round((d.total/max)*100);
      return '<div style="display:flex;align-items:center;gap:8px;margin:3px 0">'+
        '<span style="width:52px;color:var(--muted);font-size:12px">'+
        d.date.slice(5)+'</span>'+
        '<div style="flex:1;height:10px;background:var(--bg-subtle);'+
        'border-radius:6px;overflow:hidden">'+
        '<div style="height:100%;width:'+p+'%;background:var(--primary);'+
        'border-radius:6px"></div></div>'+
        '<span style="width:150px;font-size:12px;color:var(--muted)">'+
        '上传 '+d.uploads+' · 下载 '+d.downloads+' · 分享 '+d.shares+
        '</span></div>';
    }).join("");
    const users=(res.users||[]).slice(0,5).map(u=>
      '<span style="margin-right:12px;font-size:12px">'+
      escapeHtml(u.user)+' · '+(u.bytes/1048576).toFixed(1)+' MB</span>').join("");
    document.getElementById("auditStats").innerHTML=
      '<div style="font-weight:600;margin-bottom:6px">最近 7 天</div>'+bars+
      (users?'<div style="margin-top:8px;color:var(--muted)">上传 TOP：'+
        users+'</div>':'');
  }catch(e){}
}
let AUDIT_PAGE=0;
const AUDIT_SIZE=100;
function auditPage(d){
  AUDIT_PAGE=Math.max(0,AUDIT_PAGE+d);
  loadAudit();
}
const AUDIT_LABELS={upload:"上传",upload_instant:"秒传",delete:"删除",rename:"重命名",mkdir:"新建文件夹",move:"移动",copy:"复制",unzip:"解压",dav_put:"WebDAV 上传/修改",dav_mkcol:"WebDAV 新建目录",dav_delete:"WebDAV 删除",dav_move:"WebDAV 移动",dav_copy:"WebDAV 复制",trash_restore:"回收站还原",trash_delete:"回收站删除",trash_empty:"清空回收站"};
async function verifyAudit(){
  try {
    const r = await fetch('/__api__/admin/audit/verify', {cache:'no-store'});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'HTTP '+r.status);
    if (d.ok) showToast(trs('审计链完整') + ' · ' + d.checked, 'success');
    else showToast(trs('审计链异常') + ' · #' + d.first_bad, 'error');
  } catch (e) { showToast(trs('验证失败') + ' · ' + e.message, 'error'); }
}
async function loadAudit(){
  try{
    loadAuditStats();
    const kind=document.getElementById("auditKind")?.value||"";
    const res=await api("GET","admin/audit?limit="+AUDIT_SIZE+"&offset="+(AUDIT_PAGE*AUDIT_SIZE)+"&kind="+encodeURIComponent(kind));
    const el=document.getElementById("auditList");
    const pager=document.getElementById("auditPager");
    if(pager){
      const pages=Math.max(1,Math.ceil((res.total||0)/AUDIT_SIZE));
      pager.textContent=(AUDIT_PAGE+1)+" / "+pages+" · 共 "+(res.total||0)+" 条";
      const prev=document.getElementById("auditPrev"), next=document.getElementById("auditNext");
      if(prev) prev.disabled=AUDIT_PAGE<=0;
      if(next) next.disabled=AUDIT_PAGE>=pages-1;
    }
    if(!res.entries.length){el.textContent="暂无审计记录";return;}
    el.innerHTML=res.entries.map(e=>
      '<div class="log-line"><span class="time">'+escapeHtml(e.time)+'</span> '+
      '<span class="ip">'+escapeHtml(e.ip)+'</span> '+
      '<span style="color:var(--muted)">'+escapeHtml(e.user||"-")+'</span> '+
      '<span class="action">'+escapeHtml(AUDIT_LABELS[e.action]||e.action)+'</span> '+
      escapeHtml(e.target||"")+
      (e.result&&e.result!=="ok"?' <span style="color:var(--danger)">['+escapeHtml(e.result)+']</span>':'')+
      '</div>').join("");
  }catch(e){showToast(e.message,"error");}
}

async function loadDavLocks(){
  try{
    const res=await api("GET","admin/webdav/locks");
    const locks=res.locks||[];
    const box=document.getElementById("davLocks");
    if(!locks.length){box.textContent=trs("暂无锁。");return}
    box.innerHTML='<table><thead><tr><th>'+trs("文件")+'</th><th>'+trs("剩余")+'</th><th>'+trs("操作")+'</th></tr></thead><tbody>'+
      locks.map(l=>'<tr><td>'+escapeHtml(l.path)+'</td><td>'+Math.ceil(l.remaining/60)+trs(" 分钟")+'</td>'+
      '<td><button class="btn btn-ghost btn-xs" onclick="davUnlock(&#39;'+l.token+'&#39;)">'+trs("解锁")+'</button></td></tr>').join('')+
      '</tbody></table>';
  }catch(e){document.getElementById("davLocks").textContent=trs("锁列表加载失败：")+e.message}
}
async function davUnlock(tok){
  if(!confirm(trs("强制解除这个 WebDAV 锁？")))return;
  try{await api("POST","admin/webdav/unlock",{token:tok});showToast(trs("已解除锁"));loadDavLocks()}
  catch(e){showToast(e.message,"error")}
}

async function loadInfo(){
  try{
    const res=await api("GET","admin/info");
    const mounts=(res.mounts||[]).map(m=>
      '<tr><td>'+escapeHtml(m.label||m.alias||"默认")+'</td><td>'+
      escapeHtml(m.path)+' <span style="color:var(--muted)">('+
      ({rw:"读写",ro:"只读",drop:"投递箱"}[m.mode]||m.mode)+
      (m.free_gb!==undefined?' · 剩余 '+m.free_gb+'/'+m.total_gb+' GB':'')+
      ')</span></td></tr>'
    ).join("");
    const tr=res.trash||{};
    const cache=res.cache||{};
    const davUrl=res.dav_url||((res.base_url||location.origin)+"/dav/");
    const csize=((cache.bytes||0)/1024/1024).toFixed(1);
    document.getElementById("infoContent").innerHTML=
      '<table><tbody>'+
      (res.warnings&&res.warnings.length
        ? '<tr><td>提醒</td><td style="color:var(--warning,#b45309)">'+
          res.warnings.map(w=>'• '+escapeHtml(w)).join('<br>')+'</td></tr>' : '')+
      '<tr><td>共享位置</td><td><table style="margin:0"><tbody>'+mounts+'</tbody></table></td></tr>'+
      '<tr><td>监听端口</td><td>'+res.port+'</td></tr>'+
      '<tr><td>mDNS</td><td>'+(res.mdns?"已启用 "+escapeHtml(res.mdns):"未启用")+'</td></tr>'+
      '<tr><td>WebDAV</td><td>'+(res.webdav
        ? '已启用 · <code>'+escapeHtml(davUrl)+'</code> '+
          '<button class="btn btn-ghost btn-xs" data-copy="'+escapeHtml(davUrl)+'" onclick="copyShareUrl(this.dataset.copy)">复制地址</button>'
        : '已关闭（程序「工具 → WebDAV 配置」可开启）')+'</td></tr>'+
      '<tr><td>用户数</td><td>'+res.user_count+'</td></tr>'+
      '<tr><td>分享数</td><td>'+res.share_count+'</td></tr>'+
      '<tr><td>回收站</td><td>'+(tr.count||0)+' 项 · '+
        (((tr.bytes||0)/1024/1024).toFixed(1))+' MB（保留 '+(tr.days||30)+' 天）</td></tr>'+
      '<tr><td>缓存</td><td>'+csize+' MB · '+((cache.files||0))+' 个文件'+
        ' <span style="color:var(--muted);font-size:12px">'+
        escapeHtml(cache.root||"")+'</span> '+
        '<button class="btn btn-ghost" onclick="cleanCache()">清理缓存</button></td></tr>'+
      '<tr><td>缩略图缓存</td><td>命中率 '+((cache&&res.thumbs)?(res.thumbs.hit_rate||0):0)+
        '% · 命中 '+((res.thumbs&&res.thumbs.hits)||0)+' / 请求 '+
        ((res.thumbs&&res.thumbs.requests)||0)+' · 已生成 '+
        ((res.thumbs&&res.thumbs.generated)||0)+'</td></tr>'+
      '<tr><td>版本</td><td>LanShare Pro %%VERSION%%</td></tr>'+
      '</tbody></table>';
  }catch(e){showToast(e.message,"error");}
}

async function cleanCache(){
  if(!confirm("清理上传分片、缩略图、打包缓存？正在上传的文件会失败。")) return;
  try{
    const r=await api("POST","admin/clean-cache",{});
    showToast("已清理 "+((r.freed||0)/1024/1024).toFixed(1)+" MB","success");
    loadInfo();
  }catch(e){showToast(e.message,"error");}
}

function logout(){
  location.replace("/logout");
}

function loadTab(name){
  if(name==="users") loadUsers();
  else if(name==="sessions") loadSessions();
  else if(name==="devices") loadDevices();
    else if(name==="requests") loadRequests();
  else if(name==="shares") loadShares();
  else if(name==="trash") loadTrash();
  else if(name==="audit") loadAudit();
  else if(name==="info"){loadInfo();loadDavLocks()}
}
let ADMIN_TRASH=[];
function adminTrashRender(dev){
  const items=(ADMIN_TRASH||[]).filter(it=>!dev||(it.device||"")===dev);
  const box=document.getElementById("trashList");
  if(!box) return;
  box.innerHTML = items.length
    ? items.map(it=>{
        const t=new Date((it.deleted_at||0)*1000).toLocaleString();
        const size=it.size>1024*1024
          ? (it.size/1024/1024).toFixed(1)+" MB"
          : Math.max(1,Math.round(it.size/1024))+" KB";
        const dev=it.device||"";
        return '<div class="trash-row"><div class="grow">'+
          '<b>'+escapeHtml(it.vpath)+'</b>'+
          '<div class="meta">'+t+' · '+escapeHtml(it.deleted_by||"-")+
          (dev?' · '+escapeHtml(dev):'')+' · '+size+'</div>'+
          '</div><button class="btn btn-ghost" data-id="'+it.id+'" '+
          'onclick="restoreTrash(Number(this.dataset.id))">恢复</button>'+
          '<button class="btn btn-danger" data-id="'+it.id+'" '+
          'onclick="purgeTrash(Number(this.dataset.id))">永久删除</button></div>';
      }).join("")
    : '<div style="color:var(--muted);padding:16px 0">回收站是空的</div>';
}
function adminTrashFilter(dev){
  const sel=document.getElementById("adminTrashDev");
  if(sel) sel.value=dev||"";
  adminTrashRender(dev||"");
}
async function loadTrash(){
  try{
    const res=await api("GET","admin/trash");
    const s=res.stats||{};
    document.getElementById("trashStats").textContent =
      (s.count||0)+" 项 · "+(((s.bytes||0)/1024/1024).toFixed(1))+" MB · 保留 "+(s.days||30)+" 天";
    ADMIN_TRASH=res.items||[];
    const sel=document.getElementById("adminTrashDev");
    if(sel){
      const cur=sel.value||"";
      const devs=Array.from(new Set(ADMIN_TRASH.map(it=>it.device||""))).filter(Boolean);
      sel.innerHTML='<option value="">全部设备</option>'+
        devs.map(d=>'<option value="'+escapeHtml(d)+'">'+escapeHtml(d)+'</option>').join("");
      sel.value=devs.includes(cur)?cur:"";
      adminTrashRender(sel.value||"");
    }else{
      adminTrashRender("");
    }
  }catch(e){showToast(e.message,"error");}
}
async function restoreTrash(id){
  try{
    const r=await api("POST","admin/trash/restore",{id});
    showToast("已恢复到 "+r.path,"success"); loadTrash();
  }catch(e){showToast(e.message,"error");}
}
async function purgeTrash(id){
  if(!confirm("永久删除这一项？不可恢复。")) return;
  try{ await api("DELETE","admin/trash/"+id); loadTrash(); }
  catch(e){showToast(e.message,"error");}
}
async function emptyTrash(){
  if(!confirm("清空回收站？里面的文件将永久删除。")) return;
  try{
    const r=await api("POST","admin/trash/empty",{});
    showToast("已永久删除 "+r.removed+" 项","success"); loadTrash();
  }catch(e){showToast(e.message,"error");}
}
loadAlerts();
loadUsers();
</script>
<script>
const I18N=%%I18N_JS%%;
(function(){
  const SKIP=new Set(["SCRIPT","STYLE","TEXTAREA","INPUT","OPTION"]);
  const SKIP_SEL=".file-name,.col-name,.trash-name,.share-path,.share-meta,#searchInput";
  function trText(n){
    const raw=n.nodeValue; const key=raw.trim();
    if(!key||!I18N[key]) return;
    n.nodeValue=raw.replace(key,I18N[key]);
  }
  function trAttrs(el){
    if(!el.getAttribute) return;
    ["placeholder","title","aria-label"].forEach(a=>{
      const v=el.getAttribute(a);
      if(v&&I18N[v.trim()]) el.setAttribute(a,I18N[v.trim()]);
    });
  }
  function walk(node){
    if(node.nodeType===3){ trText(node); return; }
    if(node.nodeType!==1) return;
    if(SKIP.has(node.tagName)||node.matches(SKIP_SEL)) return;
    trAttrs(node);
    node.childNodes.forEach(walk);
  }
  function boot(){
    walk(document.body);
    new MutationObserver(list=>{
      list.forEach(m=>{
        if(m.type==="characterData") trText(m.target);
        else m.addedNodes.forEach(walk);
      });
    }).observe(document.body,{subtree:true,childList:true,characterData:true});
  }
  if(document.readyState==="loading")
    document.addEventListener("DOMContentLoaded",boot);
  else boot();
})();
</script>
</body></html>"""


def _dropzone_html():
    return """<div class="dropzone" id="dropZone" style="margin-top:12px">
    <div class="dz-icon">
      <svg viewBox="0 0 24 24" width="32" height="32" fill="none"
           stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <path d="m17 8-5-5-5 5M12 3v12"/>
      </svg>
    </div>
    <div class="dz-title">拖拽文件到此处，或点击选择</div>
    <div class="dz-hint">
      <label for="fileInput"><a href="#">选择文件</a></label>
      ・ <label for="dirInput"><a href="#">上传文件夹</a></label>
    </div>
    <input type="file" id="fileInput" multiple style="display:none">
    <input type="file" id="dirInput" webkitdirectory multiple style="display:none">
    <input type="file" id="zipInput" accept=".zip,application/zip" style="display:none">
    <div id="progress"></div>
    <div class="dz-hint" style="margin-top:6px">
      <a href="#" onclick="clearResume();return false">清除断点记录</a>
    </div>
  </div>
"""


def render_index(title, share_name, breadcrumbs, items, base_url,
                 readonly, total_count, total_size, thumbs_on, theme,
                 username, can_share, can_write, guest=False, share_token="",
                 mounts=None, more_href="", auth_link="", upload_parallel=3,
                 device_name="", discovery_enabled=False, is_admin=False):
    file_html = "".join(
        _render_item(it, base_url, not can_write, thumbs_on,
                     can_share and not guest, guest=guest,
                     share_token=share_token)
        for it in items)
    empty_html = "" if items else (
        '<div class="empty" id="emptyState">'
        '<div class="empty-icon">'
        '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" '
        'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" '
        'stroke-linejoin="round">'
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>'
        '</svg></div>'
        '<div class="empty-title">此目录为空</div>'
        f'<div class="empty-hint">{"拖拽文件到上方区域即可开始上传" if can_write else "该目录下没有可显示的文件"}</div>'
        '</div>')

    toolbar = []
    if can_write:
        toolbar.append('<button class="btn btn-primary" id="btnUpload" type="button">上传文件</button>')
        toolbar.append('<button class="btn" id="btnUploadDir" type="button">上传文件夹</button>')
        toolbar.append('<button class="btn" id="btnUploadZip" type="button">上传并解压</button>')
        toolbar.append('<button class="btn" id="btnNewFolder" type="button">新建文件夹</button>')
    toolbar.append('<button class="btn btn-ghost" id="btnRefresh" type="button">刷新</button>')

    chips = [("all", "全部"), ("folder", "文件夹"), ("image", "图片"),
             ("video", "视频"), ("audio", "音频"), ("doc", "文档"),
             ("code", "代码"), ("archive", "压缩包")]
    chips_html = "".join(
        f'<button class="chip{" active" if k == "all" else ""}" data-filter="{k}" '
        f'type="button">{v}</button>' for k, v in chips)

    mountbar = ""
    if mounts:
        parts = []
        for m in mounts:
            url = "/" + urllib.parse.quote(m["alias"]) + "/" if m["alias"] else "/"
            badge = {"ro": "只读", "drop": "投递箱"}.get(m["mode"], "")
            parts.append(
                f'<a class="chip" href="{url}">{escape(m["label"])}'
                + (f'<span class="mbadge">{badge}</span>' if badge else "")
                + '</a>')
        mountbar = ('<div class="mountbar">' + "".join(parts) + '</div>')

    admin_link = ""
    if is_admin:
        admin_link = (
            '<a class="icon-btn" href="/admin" target="_blank" '
            'title="管理后台" aria-label="管理后台">'
            '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round">'
            '<circle cx="12" cy="12" r="3"/>'
            '<path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83'
            'l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0'
            'v-.09a1.7 1.7 0 0 0-1.11-1.55 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1'
            '-2.83-2.83l.06-.06a1.7 1.7 0 0 0 .34-1.87 1.7 1.7 0 0 0-1.55-1H3'
            'a2 2 0 1 1 0-4h.09a1.7 1.7 0 0 0 1.55-1.11 1.7 1.7 0 0 0-.34-1.87'
            'l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.7 1.7 0 0 0 1.87.34H9'
            'a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1 1.55'
            ' 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06'
            'a1.7 1.7 0 0 0-.34 1.87V9a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09'
            'a1.7 1.7 0 0 0-1.51 1z"/></svg></a>')

    more_html = ""
    if more_href:
        more_html = ('<div id="moreBar" style="text-align:center;padding:16px 0">'
                     '<a class="btn" id="moreBtn" href="' + escape(more_href) +
                     '" onclick="return loadMore(this)">加载更多</a></div>')
    html = (INDEX_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%THEME%%", theme)
            .replace("%%TITLE%%", escape(title))
            .replace("%%SHARE_NAME%%", escape(share_name))
            .replace("%%BREADCRUMBS%%", breadcrumbs)
            .replace("%%MOUNTBAR%%", mountbar)
            .replace("%%AUTHLINK%%", auth_link
                     or ('<a class="icon-btn" href="/login" title="登录">登录</a>'
                         if guest else
                         '<a class="icon-btn" href="/logout" title="退出">退出</a>'))
            .replace("%%TOOLBAR%%", "".join(toolbar))
            .replace("%%NEARBY%%",
                     ('<button class="icon-btn" id="nearbyBtn" title="附近设备" '
                      'onclick="openNearby()"><svg viewBox="0 0 24 24" width="18" '
                      'height="18" fill="none" stroke="currentColor" stroke-width="2" '
                      'stroke-linecap="round" stroke-linejoin="round">'
                      '<path d="M5 12a7 7 0 0 1 14 0"/><path d="M8 12a4 4 0 0 1 8 0"/>'
                      '<circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/>'
                      '</svg></button>') if discovery_enabled else "")
            .replace("%%SHAREMGR%%",
                     ('<button class="icon-btn" id="shareBtn" title="分享管理" '
                      'onclick="openShareMgr()"><svg viewBox="0 0 24 24" width="18" '
                      'height="18" fill="none" stroke="currentColor" stroke-width="2" '
                      'stroke-linecap="round" stroke-linejoin="round">'
                      '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/>'
                      '<circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4"/>'
                      '<path d="m15.4 6.5-6.8 4"/></svg></button>')
                     if (can_share and not guest) else "")
            .replace("%%ADMINLINK%%", admin_link)
            .replace("%%CHIPS%%", chips_html)
            .replace("%%TOTAL%%", f"共 {total_count} 项 · {escape(total_size)}")
            .replace("%%DROPZONE%%", _dropzone_html() if can_write else "")
            .replace("%%BATCH_HIDDEN%%", ' style="display:none"' if guest else "")
            .replace("%%BATCH_MOVE%%",
                     ('<button class="batch-btn" id="batchMove">移动</button>'
                      '<button class="batch-btn" id="batchCopy">复制</button>')
                     if can_write else "")
            .replace("%%BATCH_DELETE%%",
                     '<button class="batch-btn danger" id="batchDelete">删除</button>'
                     if can_write else "")
            .replace("%%FILE_ITEMS%%", file_html)
            .replace("%%EMPTY%%", empty_html)
            .replace("%%MORE%%", more_html)
            .replace("%%BASE_URL_JS%%", json.dumps(base_url))
            .replace("%%READONLY_JS%%", "true" if not can_write else "false")
            .replace("%%THEME_JS%%", json.dumps(theme))
            .replace("%%CAN_SHARE_JS%%", "true" if (can_share and not guest) else "false")
            .replace("%%UPLOAD_PARALLEL%%", str(max(1, min(6, int(upload_parallel or 3)))))
        .replace("%%CAN_WRITE_JS%%", "true" if (can_write and not guest) else "false")
            .replace("%%USERNAME%%", escape(username))
        .replace("%%USERCHIP_EXTRA%%",
                 "" if guest else ' onclick="openPwd()" style="cursor:pointer"')
        .replace("%%GUEST_HIDDEN%%", "" if guest else " hidden")
            .replace("%%DEVICE_NAME%%", escape(device_name or ""))
            .replace("%%DEVICECHIP%%",
                     "" if guest else
                     '<button class="device-chip" id="deviceChip" '
                     'onclick="renameDevice()" title="设备名称">'
                     + escape(device_name or "命名设备") + "</button>")
            .replace("%%USER_INITIAL%%", escape((username or "?")[:1].upper())))
    return html



def render_request(token, title, path, max_mb, lang=""):
    return (REQUEST_HTML
            .replace("%%TITLE%%", escape(title or "文件请求箱"))
            .replace("%%PATH%%", escape(path or "/"))
            .replace("%%TOKEN%%", escape(token))
            .replace("%%MAX%%", str(max(1, int(max_mb))))
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%VERSION%%", APP_VERSION))


def render_login(title="登录", subtitle="请输入用户名和密码", lang=""):
    return (LOGIN_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%AUTH_CSS%%", AUTH_CSS)
            .replace("%%TITLE%%", escape(title))
            .replace("%%VERSION%%", APP_VERSION)
            .replace("%%SUBTITLE%%", escape(subtitle))
            .replace("%%HERO_TITLE%%", tr("把文件放在局域网里，<br>"
                                          "谁都能拿，也谁都放得下。", lang))
            .replace("%%HERO_DESC%%", tr(
                "浏览器打开即用，不装客户端；支持断点续传、分享链接、"
                "WebDAV 挂载和 HTTPS，数据只留在你自己的电脑上。", lang))
            .replace("%%POINT_LAN%%", tr("局域网直连", lang))
            .replace("%%POINT_DAV%%", tr("WebDAV 挂载", lang))
            .replace("%%POINT_RESUME%%", tr("断点续传", lang))
            .replace("%%POINT_LANG%%", tr("三语界面", lang))
            .replace("%%LABEL_USER%%", tr("用户名", lang))
            .replace("%%LABEL_PASS%%", tr("密码", lang))
            .replace("%%PH_USER%%", tr("输入用户名", lang))
            .replace("%%PH_PASS%%", tr("输入密码", lang))
            .replace("%%ERR_TOO_MANY%%", tr("尝试过多", lang))
            .replace("%%ERR_EMPTY%%", tr("请输入用户名和密码", lang)))


def render_setup():
    return (SETUP_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%AUTH_CSS%%", AUTH_CSS))


def render_share_page(subtitle=""):
    return (SHARE_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%AUTH_CSS%%", AUTH_CSS)
            .replace("%%SUBTITLE%%", escape(subtitle)))


def render_preview(kind: str, content: str) -> str:
    if kind == "image":
        body = f'<img src="{content}" alt="">'
    elif kind == "video":
        body = f'<video controls autoplay src="{content}"></video>'
    elif kind == "audio":
        body = f'<audio controls autoplay src="{content}"></audio>'
    elif kind == "pdf":
        body = (f'<iframe src="{content}" '
                f'style="width:100%;height:100vh;border:none"></iframe>')
    elif kind == "text":
        body = f'<pre>{content}</pre>'
    else:
        body = '<div class="empty">不支持预览此类型</div>'
    return PREVIEW_HTML.replace("%%BODY%%", body)


def render_admin(theme: str):
    return (ADMIN_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%THEME%%", theme))


from version import VERSION as APP_VERSION  # noqa: E402


SERVICE_WORKER = """
const CACHE = "lanshare-v6";
const OFFLINE = "/__offline__";
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE)
    .then(c => c.addAll([OFFLINE, "/manifest.webmanifest"]))
    .catch(() => {}).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith("/__api__/") ||
      url.pathname === "/login" ||
      url.pathname === "/logout" ||
      url.pathname.startsWith("/__thumb__/") ||
      url.pathname.startsWith("/__preview__/") ||
      url.pathname.startsWith("/__zip") ||
      url.pathname.startsWith("/__events__") ||
      url.pathname === "/healthz" ||
      url.pathname === "/version.json" ||
      url.pathname === "/manifest.webmanifest") return;
  // 静态图标：缓存优先
  if (url.pathname.startsWith("/__icon__/")) {
    e.respondWith(caches.match(e.request).then(hit => hit ||
      fetch(e.request).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy));
        return res;
      }).catch(() => caches.match(OFFLINE))));
    return;
  }
  // 页面：网络优先，断网回落到离线页
  e.respondWith(
    fetch(e.request).then(res => {
      if (res.ok && e.request.mode === "navigate") {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(e.request, copy)).catch(() => {});
      }
      return res;
    }).catch(() => caches.match(e.request).then(hit => hit ||
      (e.request.mode === "navigate" ? caches.match(OFFLINE) : Response.error())))
  );
});
"""

OFFLINE_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>离线 - LanShare</title>
<style>
:root{color-scheme:light dark}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:grid;place-items:center;
background:#f6f7fb;color:#111827;font:15px/1.6 system-ui,-apple-system,
"Segoe UI","Microsoft YaHei",sans-serif;padding:24px}
@media (prefers-color-scheme:dark){
  body{background:#0b0d12;color:#e6e8ee}
  .card{background:#151821;border-color:#262b36}
  .hint{color:#8b93a3}
}
.card{background:#fff;border:1px solid #e6e8ee;border-radius:20px;
padding:40px 36px;max-width:440px;text-align:center;
box-shadow:0 18px 50px rgba(17,24,39,.08)}
.icon{width:64px;height:64px;margin:0 auto 18px;border-radius:18px;
background:linear-gradient(135deg,#4f46e5,#7c3aed);display:grid;
place-items:center;color:#fff;font-size:30px;font-weight:700}
h1{font-size:20px;margin:0 0 8px}
p{margin:0 0 8px}
.hint{color:#6b7280;font-size:13.5px}
button{margin-top:22px;padding:11px 26px;border:0;border-radius:12px;
background:#4f46e5;color:#fff;font:inherit;font-weight:600;cursor:pointer}
button:hover{background:#4338ca}
</style></head><body>
<div class="card">
  <div class="icon">L</div>
  <h1>当前离线</h1>
  <p>与 LanShare 的连接断开了。</p>
  <p class="hint">回到同一局域网后重试；局域网内访问不依赖互联网。</p>
  <button onclick="location.reload()">重新连接</button>
</div>
</body></html>"""


# ---------- 挂载选择页 ----------
MOUNTS_HTML = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="%%THEME%%">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#4f46e5">
<title>共享位置 - LanShare</title>
<style>
%%SHARED_CSS%%
body{padding:0}
.topbar{display:flex;align-items:center;gap:12px;padding:14px 24px;
border-bottom:1px solid var(--border);background:var(--card)}
.brand{display:flex;align-items:center;gap:8px;font-weight:600;font-size:16px}
.brand .logo{width:28px;height:28px;border-radius:8px;
background:linear-gradient(135deg,var(--primary),var(--primary-h));
display:flex;align-items:center;justify-content:center;color:#fff}
.wrap{max-width:960px;margin:0 auto;padding:24px 20px 60px}
h1{font-size:22px;letter-spacing:-.01em;margin-bottom:4px}
.sub{color:var(--muted);font-size:13.5px;margin-bottom:18px}
</style></head><body>
<div class="topbar">
  <div class="brand"><span class="logo">
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
         stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>
    </svg></span>LanShare</div>
  <div style="flex:1"></div>
  %%LANGSEL%%
  <div class="user-chip"><span class="avatar">%%USER_INITIAL%%</span>
    <span class="user-name">%%USERNAME%%</span></div>
</div>
<div class="wrap">
  <h1>共享位置</h1>
  <div class="sub">选择一个位置进入；带「只读」的只能下载，带「投递箱」的只能上传。</div>
  <div class="mount-grid">%%CARDS%%</div>
</div>
</body></html>"""


def render_mounts(items, theme="light", username="", readonly=False):
    cards = []
    for it in items:
        m = it["mount"]
        badge = ""
        if m.mode == "ro":
            badge = '<span class="mbadge">只读</span>'
        elif m.mode == "drop":
            badge = '<span class="mbadge">投递箱</span>'
        cards.append(
            f'<a class="mount-card" href="{it["url"]}">'
            f'<div class="m-name">{escape(m.label)}{badge}</div>'
            f'<div class="m-path">{escape(m.path)}</div>'
            f'<div class="m-meta">{it["count"]} 项'
            + ("" if m.exists else " · 目录不存在") + '</div></a>')
    html = (MOUNTS_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%THEME%%", theme)
            .replace("%%CARDS%%", "".join(cards) or
                     '<div class="empty">还没有配置共享位置</div>')
            .replace("%%USERNAME%%", escape(username))
            .replace("%%USER_INITIAL%%", escape((username or "?")[:1].upper())))
    return html


# ---------- 投递箱 ----------
DROP_HTML = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="%%THEME%%">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#4f46e5">
<title>投递箱 - LanShare</title>
<style>
%%SHARED_CSS%%
body{min-height:100vh}
.wrap{max-width:560px;margin:0 auto;padding:48px 20px}
.card{background:var(--card);border:1px solid var(--border);border-radius:18px;
padding:28px;box-shadow:var(--shadow-md)}
h1{font-size:20px;margin-bottom:6px}
.sub{color:var(--muted);font-size:13.5px;margin-bottom:20px}
.dropzone{margin-top:6px;padding:34px 20px;text-align:center;background:var(--bg-subtle);
border:1px dashed var(--border-2);border-radius:14px;cursor:pointer;transition:all .2s}
.dropzone:hover,.dropzone.dragover{background:var(--primary-soft);border-color:var(--primary)}
.dz-title{font-size:14px;font-weight:600;margin-bottom:4px}
.dz-hint{font-size:12.5px;color:var(--muted)}
#progress{margin-top:14px;font-size:13px;color:var(--primary);min-height:20px}
#done{margin-top:14px;font-size:13px;color:var(--success)}
.who{margin-top:18px;font-size:12px;color:var(--subtle)}
</style></head><body>
%%LANGSEL_FLOAT%%
<div class="wrap">
  <div class="card">
    <h1>投递箱 · %%LABEL%%</h1>
    <div class="sub">直接把文件拖进来或点选，上传后由管理员收取；这里看不到已有文件。</div>
    <div class="dropzone" id="dz">
      <div class="dz-title">拖拽文件到此处</div>
      <div class="dz-hint">或 <a href="#" id="pick">点击选择文件</a>（可多选）</div>
      <input type="file" id="fileInput" multiple style="display:none">
    </div>
    <div id="progress"></div>
    <div id="done"></div>
    <div class="who">当前身份：%%USERNAME%%</div>
  </div>
</div>
<script>
const BASE_URL=%%BASE_URL_JS%%;
const dz=document.getElementById("dz");
const input=document.getElementById("fileInput");
document.getElementById("pick").addEventListener("click",e=>{e.preventDefault();input.click()});
dz.addEventListener("click",()=>input.click());
["dragenter","dragover"].forEach(ev=>dz.addEventListener(ev,e=>{
  e.preventDefault();dz.classList.add("dragover");}));
["dragleave","drop"].forEach(ev=>dz.addEventListener(ev,e=>{
  e.preventDefault();dz.classList.remove("dragover");}));
dz.addEventListener("drop",e=>{if(e.dataTransfer.files.length) upload(e.dataTransfer.files)});
input.addEventListener("change",()=>upload(input.files));
function setProgress(t){document.getElementById("progress").textContent=t}
async function upload(files){
  let ok=0, fail=0;
  for(let i=0;i<files.length;i++){
    const f=files[i];
    setProgress(`正在上传 ${f.name}（${i+1}/${files.length}）…`);
    try{
      await new Promise((res,rej)=>{
        const x=new XMLHttpRequest();
        x.open("POST",BASE_URL,true);
        x.setRequestHeader("X-File-Name",encodeURIComponent(f.name));
        x.onload=()=>x.status===200?res():rej(new Error("HTTP "+x.status));
        x.onerror=()=>rej(new Error("网络错误"));
        x.send(f);
      });
      ok++;
    }catch(e){fail++;}
  }
  setProgress("");
  document.getElementById("done").textContent =
    `已收到 ${ok} 个文件` + (fail?`，${fail} 个失败`:"");
  input.value="";
}

(function(){
  const banner=document.getElementById("connBanner");
  let fails=0, recovering=false;
  function setOff(v){
    v=!!v;
    if(banner){ banner.hidden=!v; banner.classList.toggle("show",v); }
    document.body.classList.toggle("offline",v);
  }
  async function ping(){
    try{
      const r=await fetch("/healthz",{cache:"no-store"});
      if(!r.ok) throw new Error("bad");
      const wasOff=fails>=3;
      fails=0; setOff(false);
      if(wasOff && typeof refreshList==="function"){
        showToast(trs("已重新连接，正在刷新…"),"info");
        refreshList();
      }
    }catch(e){
      fails++;
      if(fails>=3){ setOff(true); if(!recovering){
        recovering=true;
      }}
    }
  }
  let offlineTimer=null, offlineTries=0;
  function offlineWatch(){
    clearTimeout(offlineTimer); offlineTries=0;
    const step=async()=>{
      offlineTries++;
      await ping();
      if(offlineTries<6 && fails<3){
        offlineTimer=setTimeout(step,1500);
      }
    };
    offlineTimer=setTimeout(step,1200);
  }
  window.addEventListener("offline",offlineWatch);
  window.addEventListener("online",()=>{clearTimeout(offlineTimer);setTimeout(ping,600);});
  setInterval(ping,8000);
  const q=document.getElementById("searchInput");
  if(q){
    try{const v=sessionStorage.getItem("ls_q"); if(v&&!q.value) q.value=v;}catch(e){}
    q.addEventListener("input",()=>{try{sessionStorage.setItem("ls_q",q.value||"")}catch(e){}});
  }
  try{
    const y=Number(sessionStorage.getItem("ls_scroll")||0);
    if(y>0) setTimeout(()=>window.scrollTo(0,y),80);
  }catch(e){}
  window.addEventListener("scroll",()=>{try{sessionStorage.setItem("ls_scroll",String(window.scrollY||0))}catch(e){}},{passive:true});
})();
</script></body></html>"""


def render_drop(label, base_url, theme="light", username=""):
    return (DROP_HTML
            .replace("%%SHARED_CSS%%", SHARED_CSS)
            .replace("%%THEME%%", theme)
            .replace("%%LABEL%%", escape(label))
            .replace("%%BASE_URL_JS%%", json.dumps(base_url))
            .replace("%%USERNAME%%", escape(username)))
