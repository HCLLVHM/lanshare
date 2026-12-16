# LanShare

> 局域网文件共享：一个进程，同时是网页服务、WebDAV 服务器和桌面窗口。

[English](README.en.md) | 简体中文 · [项目主页](https://www.labdrop.top/lanshare.html)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://github.com/HCLLVHM/lanshare)
[![Tests](https://img.shields.io/badge/tests-pytest%20%7C%20smoke%20%7C%20e2e-brightgreen.svg)](https://github.com/HCLLVHM/lanshare/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-4.33.0-blue.svg)](https://github.com/HCLLVHM/lanshare/releases/latest)

<p align="center"><img src="docs/screenshot-main.png" alt="LanShare 桌面端主界面" width="100%" /></p>

**LanShare** 把一台 Windows 电脑变成本地文件服务器：手机、平板、同事的电脑用浏览器扫码就能
上传下载；资源管理器 / rclone / WinSCP 可以通过 WebDAV 挂载；桌面端是一个原生 Tkinter 窗口，
收进系统托盘常驻。默认开启登录、限速、审计，所有数据（配置、账号、回收站、证书）都写在程序
自己的目录里，整个文件夹拷走就能搬走全部设置。

**在线使用说明**：[LanShare 使用说明](https://www.labdrop.top/lanshare-guide.html) —— 安装与首次启动、共享目录权限、成员管理、WebDAV 挂载、临时分享、HTTPS 与排错。

## 下载

Windows x64 单文件版见 [Releases](https://github.com/HCLLVHM/lanshare/releases/latest)：下载 `LanShare-4.33.0.exe` 双击运行，默认监听 8765 端口，配置与数据保存在 exe 同目录（可用 `LANSHARE_DATA_DIR` 覆盖）。

## 功能

| 分类 | 说明 |
| --- | --- |
| 多共享目录 | 每个目录一个别名，模式：读写 / 只读 / 投递箱；多目录时首页是挂载选择页 |
| 文件操作 | 上传（大文件分片 + 断点续传）、下载（Range）、移动/复制、重命名、新建文件夹、批量打包 |
| 分享 | 临时链接，可设密码 / 有效期 / 下载次数 / 查看次数，带访问统计；分享页直接出二维码 |
| 回收站 | 删除进 `trash/`，管理员可恢复/永久删除/清空；保留 30 天、总量 5 GB 自动清理 |
| 账号 | 多用户（admin / viewer / editor）、角色切换、重命名、重置密码、登录会话管理（踢下线）、两步验证（TOTP） |
| 搜索 | 当前目录过滤 + 全盘文件名搜索 + 可选全文搜索 |
| 审计 | 结构化 JSONL，超 5 MB 自动轮转，可导出 CSV，支持 HMAC 签名防篡改 |
| 限速 | 全局限速，支持白天/夜间两档（按时间段自动切换） |
| 三语 | 中文 / English / Tiếng Việt，网页右上角切换，桌面端设置里切换 |
| 设备准入 | 设备审批、每个 IP 最大连接数限制，可配 ldap 登录（AD） |
| WebDAV | `http://<IP>:8765/dav/`，可用资源管理器 / rclone / WinSCP 挂载 |
| HTTPS | 可选，自签证书或自带 PEM |
| 更新与备份 | 定时备份（保留 N 份）、版本清单检查更新 |
| 桌面端 | 共享位置编辑、上传、开机自启、托盘菜单、二维码、拖拽上传（需 tkinterdnd2） |

## 快速开始

```powershell
pip install -r requirements.txt
python main.py            # 打开桌面端（默认从这里启动服务）
python main.py --server   # 只跑服务端（无界面）
```

首次启动会自动创建管理员账号（控制台或弹窗里会显示随机密码），登录后可在「成员」里改密码、
加人、改角色。首次运行有向导：目录 → 端口 → 管理员。

浏览器访问：

- 别名优先：`http://<主机名>.local:8765/`（本机解析不了时自动回落 IP）
- 直连：`http://<局域网 IP>:8765/`

手机扫码：桌面端点「二维码」（二维码内容固定用 IP，最稳）。

打包成单文件 exe：用 PyInstaller / Nuitka 把 `main.py` 打包即可，窗口版数据目录会自动落在 exe
同目录（`paths.py` 里的 `app_dir()`）。仓库不直接提交构建产物。

## 配置

`server_config.json` 常用项（完整字段见 [config.py](config.py)）：

```jsonc
{
  "port": 8765,
  "mounts": [
    {"alias": "",     "path": "D:\\share",   "mode": "rw"},
    {"alias": "资料", "path": "E:\\资料",    "mode": "ro"},
    {"alias": "投递", "path": "E:\\inbox",   "mode": "drop"}
  ],
  "language": "zh",              // zh / en / vi
  "prefer_alias": true,          // 别名优先，解析失败回落 IP
  "mdns_hostname": "your-pc",    // 默认取主机名
  "webdav_enabled": true,
  "tls_enabled": false,
  "tls_cert": "",
  "tls_key": "",
  "trash_days": 30,
  "trash_max_mb": 5120,
  "rate_limit_mbps": 0,          // 白天限速
  "rate_night_mbps": 0,          // 夜间限速（0 = 同白天）
  "rate_night_start": "23:00",
  "rate_night_end": "08:00",
  "require_login": true,
  "lan_only": true
}
```

数据文件（均在程序目录）：`server_config.json`、`users.db`、`shares.json`、`audit.jsonl`、
`filemeta.json`，以及 `share/`、`trash/`、`tmp/`、`certs/`。想换目录可以设环境变量
`LANSHARE_DATA_DIR`。

## WebDAV

```
http://<IP>:8765/dav/
```

Windows「映射网络驱动器」默认只对 HTTPS 发送 Basic 凭据；纯 HTTP 需要把
`HKLM\SYSTEM\CurrentControlSet\Services\WebClient\Parameters\BasicAuthLevel` 改为 `2`。
不想改注册表就用 rclone / WinSCP / 手机文件管理器，或者开启 HTTPS。

## HTTPS

```powershell
pip install cryptography     # 可选：用于自动生成自签证书
```

桌面端设置里打开「HTTPS」会自动在 `certs/` 生成证书；也可以自己放 PEM 并在配置里写
`tls_cert` / `tls_key`。自签证书浏览器会警告，手机首次需要手动信任。

## 测试

```powershell
python -m pytest -q test_core.py     # 单元测试（68 项）
python smoke_test.py                 # 端到端（真实起服务，自动清理）
python e2e_test.py                   # 浏览器 E2E（可选，需 playwright）
```

## 目录

```
main.py        入口（GUI / --server）
server.py      HTTP 服务（文件、分享、管理接口、WebDAV 挂载点）
gui.py         桌面端
templates.py   网页模板
mounts.py      多共享目录 / 虚拟路径
trash.py       回收站
webdav.py      WebDAV
tls.py         可选 HTTPS
i18n.py        中/英/越
users.py       账号 / 会话
share.py       分享链接
audit.py       审计日志
metrics.py     指标
version.py     版本唯一来源
CHANGELOG.md   版本历史
SECURITY.md    安全策略与漏洞报告
README.en.md   English README
docs/          截图等文档资源
```

## 许可

安全报告方式见 [SECURITY.md](SECURITY.md)。

MIT © 2026 Chengling (HCLLVHM)。历史上是内部工具，公开前已确认无硬编码密钥与个人路径。
使用前请自行确认符合所在单位的网络与数据规定。
