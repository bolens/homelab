# Naisho

Send personal data deletion request emails to hundreds of data brokers at once. Free, open-source Rails app: you compose your request, pick which companies to contact, and Naisho sends the emails via SMTP.

**Website:** https://naisho.app  
**Docs:** https://github.com/nshki/naisho#readme  
**GitHub:** https://github.com/nshki/naisho  
**Releases:** https://github.com/nshki/naisho/releases  

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `SECRET_KEY_BASE`: `openssl rand -hex 64`

2. **Deploy:** `docker compose --env-file stack.env up -d` (first run builds
   the pinned upstream revision from GitHub and may take a few minutes).
   Or deploy it as an Arcane project and set `SECRET_KEY_BASE` in the project environment.

3. **Access:** Open via Caddy (e.g. https://naisho.home or https://naisho.yourdomain.com).  
   On first request the entrypoint runs `db:prepare` and `Company.sync_all` (data broker list).

4. **SMTP:** Configure SMTP in the Naisho UI when sending deletion requests (per-request or default). Use the shared relay: host `smtp-relay`, port `587` on `mail-clients`. For **internal-only** (Mailpit), deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`; all emails appear in Mailpit's web UI. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse proxy to `naisho:3000`) |
| **Network** | `ingress-public` for Caddy; `mail-clients` for SMTP |
| **Image** | Built from https://github.com/nshki/naisho (Dockerfile in repo) |
| **Env** | `SECRET_KEY_BASE` (required); optional `TZ`, `RAILS_LOG_LEVEL` |
| **Storage** | Named volume `naisho-data` (SQLite at `/data`) |

## Caddy reverse proxy

Example Caddy vhost:

```
naisho.home, naisho.local {
  tls internal
  reverse_proxy naisho:3000
}
```

Ensure the stack is on `ingress-public` so Caddy can reach `naisho:3000`.

## Start

From this directory: `docker compose up -d`.  
Create an Arcane project → paste the compose, set `SECRET_KEY_BASE` in the project environment, deploy.
