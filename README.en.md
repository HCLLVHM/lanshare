# LanShare

> LAN file sharing: one process that is a web server, a WebDAV server and a desktop window at the same time.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://github.com/HCLLVHM/lanshare)
[![Tests](https://img.shields.io/badge/tests-pytest%20%7C%20smoke%20%7C%20e2e-brightgreen.svg)](https://github.com/HCLLVHM/lanshare/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-4.33.1-blue.svg)](https://github.com/HCLLVHM/lanshare/releases/download/v4.33.1/LanShare-4.33.1.exe)

[简体中文](README.md) | English · [Project page](https://www.labdrop.top/en/lanshare.html)

<p align="center"><img src="docs/screenshot-main.png" alt="LanShare desktop window" width="100%" /></p>

**LanShare** turns a Windows PC into a local file server: phones, tablets and colleagues' machines can upload and download over a browser (scan the QR code to open), while Explorer / rclone / WinSCP can mount it over WebDAV. The desktop app is a native Tkinter window and can live in the system tray. Login, rate limits and audit logging are on by default, and all data (config, accounts, trash, certificates) stays in the app directory — copy the folder to move the whole setup.

**Usage guide**: [LanShare Usage Guide](https://www.labdrop.top/en/lanshare-guide.html) — first launch, shared folders and roles, members, WebDAV mounting, temporary shares, HTTPS, and troubleshooting.

## Download

Get the Windows x64 single-file build from [Releases](https://github.com/HCLLVHM/lanshare/releases/download/v4.33.1/LanShare-4.33.1.exe): download `LanShare-4.33.1.exe` and run it. It listens on port 8765 by default; config and data are stored next to the exe (override with the `LANSHARE_DATA_DIR` environment variable).

## Features

| Area | Details |
| --- | --- |
| Multiple shares | Each folder gets an alias and a mode: read-write / read-only / drop box; multiple shares show a mount picker on the home page |
| File operations | Upload (chunked + resumable for large files), download (Range), move/copy, rename, new folder, batch zip |
| Sharing | Temporary links with password / expiry / download limit / view limit, access stats, QR code on the share page |
| Trash | Deletes go to `trash/`; admins can restore, delete forever or empty it; auto-cleaned after 30 days or 5 GB |
| Accounts | Multiple users (admin / viewer / editor), role changes, rename, password reset, session management (kick), TOTP two-factor auth |
| Search | Current-folder filter, whole-tree filename search, optional full-text search |
| Audit | Structured JSONL, rotates at 5 MB, CSV export, optional HMAC signing |
| Rate limits | Global limit with separate day/night speeds switched by time window |
| Languages | 中文 / English / Tiếng Việt; switch on the web page or in desktop settings |
| Device access | Device approval, per-IP connection limit, optional LDAP (Active Directory) login |
| WebDAV | `http://<IP>:8765/dav/` for Explorer / rclone / WinSCP |
| HTTPS | Optional, self-signed or your own PEM pair |
| Updates & backup | Scheduled backups with retention, version manifest update check |
| Desktop app | Share editor, upload, auto-start, tray menu, QR code, drag-and-drop upload (requires tkinterdnd2) |

## Quick start

```powershell
pip install -r requirements.txt
python main.py            # desktop app (starts the server from here)
python main.py --server   # headless server
```

On first launch an admin account is created automatically (the random password is shown in the console or a dialog). Sign in, open "Members" to change the password, add users and set roles. The first-run wizard walks through folder → port → admin.

Open in a browser:

- Alias first: `http://<hostname>.local:8765/` (falls back to IP if local resolution fails)
- Direct: `http://<LAN IP>:8765/`

Phone: click "QR code" in the desktop window (the code always uses the IP, which is the most reliable).

Build a single-file exe with PyInstaller / Nuitka from `main.py`; in windowed mode the data directory defaults to the exe directory (`app_dir()` in `paths.py`). Build outputs are not committed.

## Configuration

Common fields in `server_config.json` (full list in [config.py](config.py)):

```jsonc
{
  "port": 8765,
  "mounts": [
    {"alias": "",     "path": "D:\\share",   "mode": "rw"},
    {"alias": "Docs", "path": "E:\\docs",    "mode": "ro"},
    {"alias": "Inbox","path": "E:\\inbox",   "mode": "drop"}
  ],
  "language": "zh",              // zh / en / vi
  "prefer_alias": true,          // alias first, fall back to IP
  "mdns_hostname": "your-pc",    // hostname by default
  "webdav_enabled": true,
  "tls_enabled": false,
  "tls_cert": "",
  "tls_key": "",
  "trash_days": 30,
  "trash_max_mb": 5120,
  "rate_limit_mbps": 0,          // daytime limit
  "rate_night_mbps": 0,          // nighttime limit (0 = same as day)
  "rate_night_start": "23:00",
  "rate_night_end": "08:00",
  "require_login": true,
  "lan_only": true
}
```

Runtime data lives in the app directory: `server_config.json`, `users.db`, `shares.json`, `audit.jsonl`, `filemeta.json`, plus `share/`, `trash/`, `tmp/`, `certs/`. Set `LANSHARE_DATA_DIR` to move it.

## WebDAV

```
http://<IP>:8765/dav/
```

Windows "Map network drive" only sends Basic credentials over HTTPS by default; for plain HTTP set `HKLM\SYSTEM\CurrentControlSet\Services\WebClient\Parameters\BasicAuthLevel` to `2`. Otherwise use rclone / WinSCP / a mobile file manager, or enable HTTPS.

## HTTPS

```powershell
pip install cryptography     # optional: auto-generate a self-signed certificate
```

Turning on HTTPS in desktop settings creates a certificate under `certs/`; you can also provide your own PEM files via `tls_cert` / `tls_key`. Browsers warn about self-signed certificates; trust it manually on phones once.

## Tests

```powershell
python -m pytest -q test_core.py     # unit tests (68)
python smoke_test.py                 # end-to-end (real server, cleans up)
python e2e_test.py                   # browser E2E (optional, needs playwright)
```

## Layout

```
main.py        entry point (GUI / --server)
server.py      HTTP server (files, sharing, admin API, WebDAV)
gui.py         desktop window
templates.py   web templates
mounts.py      shares / virtual paths
trash.py       trash
webdav.py      WebDAV
tls.py         optional HTTPS
i18n.py        zh / en / vi
users.py       accounts / sessions
share.py       share links
audit.py       audit log
metrics.py     metrics
version.py     single source of version
CHANGELOG.md   release history
```

## Security

See [SECURITY.md](SECURITY.md) for the vulnerability reporting process, supported versions and deployment hardening notes.

## License

MIT © 2026 Chengling (HCLLVHM). Previously an internal tool; checked for hard-coded secrets and personal paths before publishing. Make sure use complies with your organization's network and data rules.
