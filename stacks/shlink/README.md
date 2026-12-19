# Shlink

Self-hosted **URL shortener**: short links, redirects, REST API, visit analytics, and optional geolocation. Use the web UI at [app.shlink.io](https://app.shlink.io) (add your server URL and API key) or self-host the web client. Separate from YOURLS (which lives at `urls.yourdomain.com` in this repo); Shlink is at `short.yourdomain.com`.

**Website:** https://shlink.io
**Docs:** https://shlink.io/documentation
**GitHub:** https://github.com/shlinkio/shlink
**Docker image:** https://hub.docker.com/r/shlinkio/shlink

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `DEFAULT_DOMAIN` to your short-domain hostname (no `https://`), e.g. `short.yourdomain.com`. Must match the Caddy hostname.
   - Set `IS_HTTPS_ENABLED=true` (default) when behind Caddy with HTTPS.
   - Set `GEOLITE_LICENSE_KEY` (get a free key at [MaxMind GeoLite2](https://www.maxmind.com/en/geolite2/signup)). Shlink works without it but geolocation will be disabled.
   - Optional: set `INITIAL_API_KEY` to a generated key (e.g. `openssl rand -hex 32`), or leave empty and create one after first run: `docker exec shlink shlink api-key:generate`.
2. **Deploy:** `docker compose up -d` (or deploy it as an Arcane project and set the same vars).
3. **Access:** Open via Caddy at `https://short.yourdomain.com`. Use [app.shlink.io](https://app.shlink.io) to manage short URLs: add server URL `https://short.yourdomain.com` and the API key.

The default SQLite database lives in `shlink_sqlite`, mounted at
`/etc/shlink/data`. Keep SQLite on local storage with a single writer. Shlink
recommends an external database for production use. See the
[supported database engines](https://shlink.io/documentation/supported-db-engines/).

## Adopt persistent storage on an existing installation

Before recreating a container from an earlier example, confirm where its live
database is stored. A mount at `/data` alone leaves Shlink's default SQLite
database in the container's writable layer.

Stop the writer and capture the existing `/etc/shlink/data` directory,
including SQLite companion files if present. Back up the captured app data and
deployment inputs using [Restic](../../documents/BACKUP-AND-RECOVERY.md).
Verify an isolated restore and SQLite integrity. Seed the empty
`shlink_sqlite` volume with the recovered files and their original ownership
before recreating the container. Mount the complete directory so SQLite can
manage journal files alongside the database.

Recreate with the same image. Compare the original short links, visits, tags,
and API key records and check app readiness. Keep the existing `/data` volume
for deployments that use it for GeoLite or other data. Retain the verified
recovery point for rollback.

## Infisical delivery

Keep the configured `GEOLITE_LICENSE_KEY` and `INITIAL_API_KEY` in a dedicated
Infisical project at `prod:/`. The latter is a bootstrap input. Shlink keeps
its registered API keys in the database, and changing the environment value
does not rotate an existing key.

Stage the configured values in `secrets/infisical.env` using one literal
`KEY=value` per line. Use a mode-`0700` directory and a mode-`0600` file.
Docker Compose 2.30 or later reads the file in raw mode through the override.
Verify exact read-back and the effective environment before deleting the old
assignments from `stack.env` and any mirrors.

```bash
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.infisical.yml up -d
```

For default file discovery, link the override as `docker-compose.override.yml`
or add the required binding to an existing local override. Keep the active
override in explicit file lists. Follow the
[Infisical delivery workflow](../../documents/INFISICAL-DELIVERY.md) for refresh
and offline recreation.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `shlink:8080`) |
| **Network** | `ingress-public` (external), Caddy can reach `shlink:8080` |
| **Image** | `shlinkio/shlink:stable` (override with `SHLINK_IMAGE` in `stack.env`) |
| **Env** | `DEFAULT_DOMAIN`, `IS_HTTPS_ENABLED`, `GEOLITE_LICENSE_KEY` (required); optional `INITIAL_API_KEY`, `TRUSTED_PROXIES` (use `2` when behind Caddy + Cloudflare Tunnel; see `stack.env.example`) |
| **Storage** | `shlink_sqlite` at `/etc/shlink/data` and `shlink_data` at `/data`. For an external DB, see the commented block in `docker-compose.yml`. |

## Caddy reverse proxy

The repo's `Caddyfile.example` already includes a block for `short.yourdomain.com` (and `short.home`, `short.local`) proxying to `shlink:8080` with `header_up X-Forwarded-Proto https`. Ensure the stack is on `ingress-public`.

Example (hostnames must match `DEFAULT_DOMAIN`):

```
short.home, short.yourdomain.com {
  reverse_proxy shlink:8080 {
    header_up X-Forwarded-Proto https
  }
}
```

## API key

If you did not set `INITIAL_API_KEY`, generate one after the first run:

```bash
docker exec shlink shlink api-key:generate
```

Use this key in the [Shlink web client](https://app.shlink.io) when adding your server (URL = `https://short.yourdomain.com`).

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose, set `DEFAULT_DOMAIN`, `GEOLITE_LICENSE_KEY`, and optional `INITIAL_API_KEY` in the project environment.
