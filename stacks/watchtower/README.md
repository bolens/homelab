# Watchtower

Automatically updates running containers when new images are available. Uses the Docker socket on the host.

This stack uses **nickfedor/watchtower** (maintained fork). The original containrrr/watchtower image is archived and fails on Docker 29+ with "client version 1.25 is too old. Minimum supported API version is 1.44".

**Website:** https://gowatchtower.org
**Docs:** https://gowatchtower.org
**GitHub:** https://github.com/nicholas-fedor/watchtower
**Docker image:** https://hub.docker.com/r/nickfedor/watchtower
**Releases:** https://github.com/nicholas-fedor/watchtower/releases

## Quick start

`docker compose up -d` from this directory (or deploy as a stack in Portainer). By default: polls every 24 hours and removes old images after updating.

## Configuration

| Item | Details |
|------|---------|
| **Volume** | `/var/run/docker.sock` (required) |
| **Network** | `telemetry` (external), so Prometheus can scrape `watchtower:80` |
| **Env** | See [ENV-VARS.md](../../documents/ENV-VARS.md) and [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) for TZ/locale and shared resources. |

**Key env vars (in `docker-compose.yml`):**

- `WATCHTOWER_POLL_INTERVAL=86400`, check every 24h. Override or use `--schedule "0 0 3 * * *"` in `command` for cron-style.
- `WATCHTOWER_CLEANUP=true`, remove old images after update.
- `WATCHTOWER_LABEL_ENABLE=false`, if `true`, only containers with label `com.centurylinklabs.watchtower.enable=true` are updated.
- **HTTP API (manual updates)**, Compose enables `WATCHTOWER_HTTP_API_UPDATE`, `WATCHTOWER_HTTP_API_PERIODIC_POLLS`, and `WATCHTOWER_HTTP_API_PORT=80` so Caddy can reach the API on port 80. Set `WATCHTOWER_HTTP_API_TOKEN` in `stack.env` (required; copy from `stack.env.example` if needed). Example: `curl -X POST -H "Authorization: Bearer <token>" https://watchtower.example.com/v1/update`. Docs: [HTTP API](https://gowatchtower.org/configuration/http-api/).
- **Prometheus metrics**, `WATCHTOWER_HTTP_API_METRICS=true` exposes `GET /v1/metrics` (same port and Bearer token). Wire-up: `stacks/prometheus/prometheus.yml.example` includes a `watchtower` scrape job; create `~/.config/prometheus/rules/watchtower_bearer_token` with the same token (see `stacks/prometheus/watchtower_bearer_token.example` and [Prometheus README](../prometheus/README.md)). Docs: [Metrics](https://gowatchtower.org/http-api/endpoints/metrics/).
- **Gotify notifications:** Set `WATCHTOWER_NOTIFICATION_URL=gotify://gotify:80/APPLICATION_TOKEN?disabletls=yes` and `WATCHTOWER_NOTIFICATION_REPORT=true` in private `stack.env`. Use a dedicated Gotify application token. Both variables are injected through `env_file`; do not override them with empty interpolated values. A stopped Watchtower stays stopped during notification migration.

**Update only selected containers:** Set `WATCHTOWER_LABEL_ENABLE=true` in this stack, and add to each service you want updated:

```yaml
labels:
  - "com.centurylinklabs.watchtower.enable=true"
```

## Troubleshooting

**"Client version 1.25 is too old. Minimum supported API version is 1.44"**, The old containrrr image is incompatible with Docker 29+. This stack uses the maintained fork `nickfedor/watchtower` (Docker API 1.43+). If the error persists: `docker compose pull && docker compose up -d --force-recreate`.

## Start

`docker compose up -d` from this directory.

## Secret delivery and stopped-stack verification

For Infisical-backed deployments, store `WATCHTOWER_HTTP_API_TOKEN` and the complete
`WATCHTOWER_NOTIFICATION_URL` in `prod:/`. The notification URL contains the Gotify
application token. Export only those keys to a private local cache, inject them
through an explicit Compose override, and use the recorded wrapper for lifecycle
commands. Verify the resolved model and authenticated API before removing the old
assignments from `stack.env` and any separate `.env`.

Keep cache directories mode `0700` and files mode `0600`, outside Git. The cache
supports startup during an Infisical outage. Prometheus's bearer-token file is a
consumer of the same API credential. Preserve its value and access permissions
when changing delivery. Rotate the credential in Infisical and update both
consumers together.

To verify an intentionally stopped instance, use an isolated network and a Docker
API proxy that denies writes. Enable only the `metrics,config` HTTP endpoints,
set monitor-only, no-pull, and no-restart, and disable cleanup, periodic polling,
update-on-start, label precedence, and startup notifications. Verify authenticated
metrics, denial of anonymous requests, and the reported read-only configuration.
Do not invoke the update route or send a test notification as a startup check.
Return the instance to its stopped state afterward. Remove only unshared images
whose immutable registry references are still downloadable, preserving the
cache-backed deployment inputs.
