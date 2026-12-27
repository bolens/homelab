# Diun

Docker image update notifier. Watches your running containers' images and sends a notification when new tags are available (e.g. Telegram, Discord, webhook). Complements Watchtower: you see what changed before or after Watchtower pulls. No web UI; no Caddy reverse proxy needed.

**Website:** https://crazymax.dev/diun
**Docs:** https://crazymax.dev/diun/
**GitHub:** https://github.com/crazy-max/diun
**Docker image:** https://hub.docker.com/r/crazymax/diun
**Releases:** https://github.com/crazy-max/diun/releases

## Quick start

1. Copy `stack.env.example` → `stack.env` and set at least one notifier (e.g. `DIUN_NOTIF_TELEGRAM_TOKEN` and `DIUN_NOTIF_TELEGRAM_CHATIDS`).
2. Start: `docker compose --env-file stack.env up -d` from this directory (or deploy it as an Arcane project and add the env vars in the stack).
3. Check logs: `docker compose logs -f diun`.

## Configuration

| Item | Details |
|------|---------|
| **Volumes** | `diun_data` (bbolt DB for image manifests). |

Diun reaches Docker through a dedicated read-only socket proxy on an internal
stack network. The proxy exposes only container, image, daemon information,
ping, and version endpoints; mutating API requests are disabled.
| **Env** | See [ENV-VARS.md](../../documents/ENV-VARS.md) and [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) for TZ/locale and shared resources. Diun-specific: schedule, notifiers (see below). |
| **Schedule** | Default `0 */6 * * *` (every 6 hours). Override `DIUN_WATCH_SCHEDULE` (cron). |

### Notifiers (env vars)

- **Telegram:** `DIUN_NOTIF_TELEGRAM_TOKEN` (from @BotFather), `DIUN_NOTIF_TELEGRAM_CHATIDS` (comma-separated).
- **Discord:** `DIUN_NOTIF_DISCORD_WEBHOOKURL`.
- **Mail (SMTP):** Use the shared **Postfix** relay. Set in `stack.env`:
  - `DIUN_NOTIF_MAIL_HOST=smtp-relay`
  - `DIUN_NOTIF_MAIL_PORT=587`
  - `DIUN_NOTIF_MAIL_SSL=false` (STARTTLS on 587)
  - `DIUN_NOTIF_MAIL_FROM=diun@yourdomain.com`
  - `DIUN_NOTIF_MAIL_TO=you@yourdomain.com`
  - Leave `DIUN_NOTIF_MAIL_USERNAME` and `DIUN_NOTIF_MAIL_PASSWORD` empty for the relay (no auth).
  - For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`; all alerts appear in the Mailpit web UI. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
- **Gotify (internal):** Use the native notifier on `telemetry`:
  - `DIUN_NOTIF_GOTIFY_ENDPOINT=http://gotify:80`
  - `DIUN_NOTIF_GOTIFY_TOKEN=<dedicated application token>`
  - `DIUN_NOTIF_GOTIFY_PRIORITY=5`
  - Remove old ntfy notifier variables only after testing Gotify delivery. Keep other notifier settings.
- **Webhook / Slack / Gotify / etc.:** See [Diun config](https://crazymax.dev/diun/config/) and [notifiers](https://crazymax.dev/diun/config/notif/).

### Secret delivery and upgrades

A secrets manager can own the dedicated notifier token. Import the existing value
without rotating it, deliver an explicit allowlist to a mode-0600 cache outside
Git, and keep its directory mode 0700. Supply it through the recorded Compose
wrapper. After verifying the complete effective model, remove migrated assignments
from `stack.env` and any separate `.env` mirror. Startup reads the verified cache
without contacting the secrets manager. Preserve the notifier identity, watch
schedule, endpoints, and Docker API restrictions.

Before updating, quiesce Diun and back up its configuration and complete data
volume. Restore copies in isolation, verify file integrity and metadata, and use
native `image list --raw` and `image inspect --raw` to prove the original image
manifests remain readable with both images. Isolated rehearsals must disable
startup scans and block outbound notification delivery. Compare all original
manifests after rollout while allowing normal newly discovered images. Check the
socket proxy independently. After a Docker daemon socket replacement, a running
proxy can retain an obsolete bind mount and return HTTP 503. Verify the socket
binding, refresh only that proxy if needed, and confirm ping succeeds while POST
requests remain denied.

### Watch only selected containers

By default Diun watches all containers. To watch only stacks you care about:

1. Set `DIUN_PROVIDERS_DOCKER_WATCHBYDEFAULT=false` in this stack's env.
2. Add to each service you want to watch: `labels: - "diun.enable=true"`.

## Start

`docker compose up -d` from this directory.
