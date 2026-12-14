# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 4.33.x | ✅ |
| < 4.33 | ❌ |

Only the latest 4.33.x release receives security fixes.

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Report privately through GitHub Security Advisories:

- https://github.com/HCLLVHM/lanshare/security/advisories/new

Include the affected version, a short description, reproduction steps and, if possible, a proof of concept. Do not include real user data, credentials or production logs. You can expect an initial acknowledgement within 7 days; fixes are released as a patch version and credited in the advisory unless you prefer to stay anonymous.

## Scope

In scope:

- Authentication or authorization bypass in the HTTP API, WebDAV endpoint or desktop admin actions
- Path traversal, arbitrary file read/write, upload or share-link bypass
- Remote code execution, SSRF against LAN services, SQL/command injection
- Audit log tampering that defeats the HMAC signature
- Leaks of secrets stored by the app (`users.db`, `server_config.json`, certificates)

Out of scope:

- Findings that require the attacker to already control the server machine or its user account
- Self-signed certificate warnings
- Denial of service from an attacker on the same LAN with enormous bandwidth
- Issues in third-party dependencies without a demonstrated impact on LanShare (report them upstream, or here if LanShare's usage is unsafe)

## Deployment hardening

LanShare is designed for trusted LANs and starts in HTTP mode with password login. Before exposing it beyond a trusted LAN:

1. Enable HTTPS (desktop settings or `tls_enabled` + PEM files) and never forward plain HTTP to the internet.
2. Put it behind a VPN or an authenticated reverse proxy (e.g. Cloudflare Tunnel with Access) instead of opening port 8765 on the router.
3. Keep `require_login` on, use strong unique passwords, and enable TOTP for admin accounts.
4. Restrict `mounts` to the folders that actually need sharing; prefer `ro` or `drop` for untrusted users.
5. Protect the data directory: `server_config.json` can contain plaintext LDAP/AdGuard bind passwords, `users.db` holds password hashes and `*.pem` / `*.key` are private keys. Do not commit, sync to public storage or share these files.
6. Enable the audit log and configure `audit_hmac_key` if you rely on logs for accountability.
7. Update the app and dependencies when patch releases are published (Dependabot watches `requirements.txt` and the CI workflow weekly).
