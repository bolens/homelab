# Uptime Kuma

Uptime Kuma is deprecated here: its monitors live in a UI-edited SQLite
database rather than in Git, and it runs a second alerting system beside
Alertmanager.

> Use the [Prometheus uptime checks](../prometheus/uptime/README.md) for new
> deployments. Its README describes the migration, including a read-only
> export that generates targets from an existing Kuma database.

Self-hosted uptime monitoring and status page. Monitors HTTP(s), TCP, ping, and more; supports many notification channels (Telegram, email, Discord, etc.).

**Website:** https://uptime.kuma.pet
**Docs:** https://github.com/louislam/uptime-kuma/wiki
**GitHub:** https://github.com/louislam/uptime-kuma
**Docker image:** https://hub.docker.com/r/louislam/uptime-kuma
**Releases:** https://github.com/louislam/uptime-kuma/releases

## Quick start

1. Start: `docker compose up -d` from this directory (or deploy it as an Arcane project).
2. Open via Caddy (e.g. https://kuma.home or https://status.yourdomain.com) and create the admin account. No host port is exposed; Caddy reaches `uptime-kuma:3001` through `ingress-admin`.

## Upgrading from v1

Before the first v2 start, stop the stack and back up the complete
`uptime_kuma_data` volume. The initial v2 startup migrates the database and can
take several minutes or longer. Follow the container logs and do not interrupt
the migration; if it is interrupted, restore the backup before retrying.

Badge URLs that specify `:duration` must use an explicit unit in v2, such as
`24h`, `30d`, or `1y`.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `uptime-kuma:3001`) |
| **Volume** | `uptime_kuma_data` (persistent data) |
| **Network** | `ingress-admin` for Caddy; `mail-clients` for SMTP; private `docker-api` for container metadata; `telemetry` for Gotify |
| **Env** | See [ENV-VARS.md](../../documents/ENV-VARS.md) and [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) for TZ/locale and shared resources. |

Docker container monitors connect to
`tcp://uptime-kuma-docker-socket-proxy:2375` over a private internal network.
The proxy permits container inspection but blocks Docker API mutations.

### Arcane replacement checks

Keep the former Portainer HTTP and remote-agent monitors paused so historical heartbeats remain available. Add an `Arcane` HTTPS monitor for `/api/health`, a `Container: Arcane` Docker monitor on the local read-only socket proxy, and a remote agent push monitor fed by the existing host reporter's container-health check. Copy notification associations and grouping from the corresponding old host checks. Remove the retired agent from the reporter inventory after the replacement push succeeds. Never reuse an old push token for a new monitor.

Follow the [Arcane retirement sequence](../arcane/README.md#retire-portainer-and-verify). Verify replacement heartbeats before stopping the old components. Back up and restore-check Kuma before any stopped-database maintenance. Public status pages should refer to the new monitor IDs.

### Monitoring baseline

The managed baseline is in
[`scripts/uptime-kuma-baseline.sql.example`](../../scripts/uptime-kuma-baseline.sql.example).
It configures:

- 90-day heartbeat retention.
- Two retries at 30-second intervals, a 15-second timeout, and 30-minute
  reminder intervals.
- 30-second checks for critical public services; 60 seconds for other checks.
- Public HTTPS monitors for services that should be reachable through Caddy.
- A `Critical Containers` group using the read-only Docker socket proxy.
- `Homelab Gotify` as the default notification for active non-group monitors.

The baseline can be reapplied while Uptime Kuma is stopped:

```bash
docker run --rm --entrypoint sqlite3 \
  -v uptime-kuma_uptime_kuma_data:/app/data \
  louislam/uptime-kuma:2 \
  /app/data/kuma.db < ../../scripts/uptime-kuma-baseline.sql.example
```

### Comic worker alerts

Keep the Mylar HTTPS monitor and add a **Docker Container** monitor for `mylar3`
under **Critical Containers**, using the existing read-only Docker host. Attach
the same notification routes as the Mylar HTTPS monitor. Use a 60-second interval,
two retries at 30 seconds, and a 30-minute reminder interval.

When the optional Komga maintenance worker is deployed, add another container
monitor using its actual Compose container name. Mylar's probe detects dead
workers and 15-minute progress stalls. The normalizer probe detects conversion
and maintenance errors or stale checks. These monitors appear on the private
Kuma dashboard, while Docker-aware dashboards display each container's health.
No API key or new public endpoint is required for either container monitor.

### Notifications

`Homelab Gotify` uses the native Gotify provider at `http://gotify:80` over
`telemetry`, with a dedicated application token and priority 5. The browser/client
hostname is selected in the Gotify stack ingress configuration. `Homelab SMTP` is the fallback and uses
`smtp-relay:587` over `mail-clients`; its sender and recipient match the DIUN
mail notification settings. Test both integrations from **Settings →
Notifications** after changing either service.

Public service checks use HTTPS through Caddy. Container state checks use the
restricted Docker socket proxy and complement, rather than replace, Prometheus
metrics and alerting.

### Database maintenance

Keep backups outside the live Docker volume. Stop Uptime Kuma before copying or
vacuuming `kuma.db`, run `PRAGMA quick_check`, and retain the compressed backup
until the restarted service and monitors have been verified.

### Status pages

The managed status-page and dashboard-group baseline is in
[`scripts/uptime-kuma-status-pages.sql.example`](../../scripts/uptime-kuma-status-pages.sql.example).
It creates three non-indexed public pages:

- `https://status.bolens.dev/status/services` for user-facing services.
- `https://status.bolens.dev/status/media` for streaming, libraries, and media
  automation.
- `https://status.bolens.dev/status/infrastructure` for public edge, identity, observability, and
  developer-platform endpoints.

The pages intentionally omit Docker, database, and other private implementation
details. Monitor URLs are not published as links. The root
`https://status.bolens.dev/` redirects to the services page; the administrative
UI remains available at `https://kuma.bolens.dev/`.

Each page has an RSS title configured for incident subscriptions. Before
planned work, create a maintenance window in **Maintenance → Schedule
Maintenance**, select only the affected monitors, and publish the notice to the
relevant status page. Close the window after verification rather than muting
notification integrations globally.

### Functional checks

Landing-page checks use application health endpoints where available, including
Authentik, Gitea, Harbor, Jellyfin, MinIO, Navidrome, Nextcloud, and Seafile.
SMTP submission is checked directly on `smtp-relay:587`. AdGuard Home, Pi-hole,
and Unbound are represented by Docker monitors whose container health checks
perform local DNS resolution.

Restic uses a push monitor with a 26-hour grace period. Its success, incomplete,
and failure callbacks travel only over the internal `monitoring-push` network;
the backup network remains isolated. The first successful scheduled backup
replaces the initialization heartbeat.

## Troubleshooting

**Caddy access fails:**

1. Confirm Caddy and Uptime Kuma share `ingress-admin`.
2. From Caddy, verify `http://uptime-kuma:3001` responds.
3. Configure monitors with their HTTPS URLs.

## Start

`docker compose up -d` from this directory.

## Reader health checks

Kuma joins `ingress-public` and `ingress-sensitive` for internal reader and identity readiness probes. This grants a trusted monitoring service access to those peers. Keep its administration private. Internal reader checks use native service DNS and ports, with the configured Host header where required. Disable redirect following when a readiness result intentionally returns a login redirect. Keep anonymous edge checks expecting the authentication gate separate from application health, and monitor Authentik readiness independently. The read-only Docker socket proxy remains unchanged.


## Updating within v2

The stack pins Uptime Kuma 2.5.13 and its Docker socket proxy by digest. This
release includes security fixes and corrections for push retries, monitor
timeouts and status-page caching. See the
[upstream release notes](https://github.com/louislam/uptime-kuma/releases/tag/2.5.13).
Versions since 2.5.8 remove TLS support from the generic TCP Port monitor. Use a
protocol-aware monitor when a TLS handshake is required, rather than treating a
successful TCP connection as a TLS check.

Stop Kuma and back up the entire data volume plus every owning Compose override,
environment file and mounted customization. Restore to a separate private
location and verify SQLite structure, protected configuration records and
historical heartbeats before updating. Exercise the old and candidate images on
separate recovered working copies with no production networks or published
ports. Pause monitors only in those disposable copies, and mock notification
transports when checking local provider customizations. Preserve existing
monitor activation, notification credentials, status pages and account records
in production. Retain rollback material until live behavior and data checks pass.

The example has no environment credentials. If local environment files contain
credentials, keep their canonical values in Infisical and install verified local
runtime delivery before deployment. Notification credentials configured through
Kuma's UI live in its database. Preserve them through backup and recovery. Do not
replace database values with secret-manager references that Kuma cannot resolve,
or print them while comparing data. Normal restarts must use the verified local
configuration without requiring the secret manager to be available.

A local mounted notification provider shadows the corresponding file in the
image. Compare the full upstream provider between versions and test the local
policy before retaining it. Keep credentials out of the patch and preserve its
existing delivery rules during an image update.
