# Vaultwarden

Lightweight, self-hosted password manager compatible with Bitwarden clients (browser extensions, mobile apps, CLI).

**Website:** https://www.vaultwarden.net
**Docs:** https://github.com/dani-garcia/vaultwarden/wiki
**GitHub:** https://github.com/dani-garcia/vaultwarden
**Docker image:** https://hub.docker.com/r/vaultwarden/server
**Releases:** https://github.com/dani-garcia/vaultwarden/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - If using Caddy (or another reverse proxy), set `DOMAIN=https://vault.yourdomain.com`.
   - Set `SIGNUPS_ALLOWED=true` only until you create your account, then set to `false`.
   - (Optional) To enable the admin panel at `/admin`, set `ADMIN_TOKEN`. Generate with: `openssl rand -base64 48`.
   - Set `TZ` if different from America/Denver.
2. **Deploy:** `docker compose --env-file stack.env up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **First run:** Open the web UI via Caddy, create your account, then set `SIGNUPS_ALLOWED=false` and redeploy.

The stack uses a **named volume** `vw_data` so it works when deployed from Arcane's Compose editor.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `vaultwarden:80`) |
| **Network** | `ingress-sensitive` (external), dedicated Caddy-to-service ingress |
| **Image** | vaultwarden/server (Docker Hub) |
| **Env** | `DOMAIN` recommended when behind HTTPS; `SIGNUPS_ALLOWED`; optional `ADMIN_TOKEN`, `WEBSOCKET_ENABLED` |
| **Storage** | Named volume: `vw_data` (SQLite DB and attachments) |

## Caddy

Point your Caddy vhost at `http://vaultwarden:80` and enable WebSocket support if you use the browser extension or desktop app. Set `DOMAIN` to your public URL so attachments and WebSocket work correctly.

## Clients

Use official Bitwarden apps and extensions; set the server URL to your Vaultwarden instance (e.g. `https://vault.yourdomain.com`).

## Updates

Compose pins Vaultwarden 1.37.5 by version and digest. This release validates configuration more strictly, so review invalid numeric values before deployment. Preserve existing credentials and registration policy.

Quiesce Vaultwarden and back up the complete data volume, private configuration, SQLite database, attachments, and key files. Restore copies in isolation and verify database integrity and existing account and cipher records before updating. Afterward, check the web vault, existing clients, attachments, and database records. Rollback requires the verified data backup and its original compatible image.
