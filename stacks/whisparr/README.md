# Whisparr

Adult movie collection manager for Usenet and torrents (Servarr family). Monitors indexers, sends grabs to download clients, and organizes files, same workflow as Radarr, separate library and metadata.

**Website:** https://whisparr.com/
**Docs:** https://wiki.servarr.com/whisparr
**GitHub:** https://github.com/Whisparr/Whisparr
**Docker image:** https://github.com/thespad/docker-whisparr (multi-arch `ghcr.io/thespad/whisparr`)

> There is no LinuxServer.io Whisparr image; this stack uses **thespad**'s image (Alpine-based, port **6969**).

## Quick start

1. **Shared networks** (for DNS to NZBGet, qBittorrent, Prowlarr, etc.):
   ```bash
   docker network create usenet
   docker network create torrents
   ```
   See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) if these already exist on your host.

2. **Environment and host paths**
   - Run `./prepare-stack.sh` (creates `stack.env` from the example and ensures required networks exist).
   - Set `PUID`, `PGID` (or rely on `shared.env` for TZ/locale).
   - Set `WHISPARR_CONFIG_PATH` and the unified `WHISPARR_MEDIA_PATH`.

3. **Deploy:**
   ```bash
   docker compose up -d
   ```

4. **First run**
   - Open `https://whisparr.home` (or your Caddy hostname).
   - Add download clients (e.g. `http://nzbget:6789`,
     `http://qbittorrent:8080`), indexers (Prowlarr), and root folder
     **`/data/adult`**.
   - For NZBGet, map remote `/downloads/` to local
     `/data/downloads/usenet/`.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no published host port); upstream `whisparr:6969` |
| **Networks** | `ingress-admin`, `usenet`, `torrents` |
| **Image** | `ghcr.io/thespad/whisparr:latest` |
| **Env** | `TZ`, `PUID`, `PGID`, `WHISPARR_CONFIG_PATH`, `WHISPARR_MEDIA_PATH` |
| **Storage** | Config bind → `/config`; `${WHISPARR_MEDIA_PATH}` → `/data`; adult library at `/data/adult` |

## Caddy reverse proxy

`caddy_snippet.conf` in this directory proxies `whisparr.home` / `whisparr.local` with internal TLS. For a public hostname, add your own site block (strongly recommend **Cloudflare Access** or equivalent); this UI is not intended to be world-exposed without protection.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Infisical secret delivery

An optional Infisical project can own the Whisparr API key and configured download-
client, indexer and notification credentials. Keep production values in `prod:/`; keep
committed examples as placeholders.

Native settings and databases remain required consumers of these credentials.
Migrating a value to Infisical does not remove it from the application or rotate
it. Coordinate rotations across the server, clients and Infisical, then verify
authentication. Refreshing an environment cache alone does not change a native
API key or database password.

For environment-based credentials, use an owner-only delivery cache and an
explicit deployment wrapper. Verify that the resolved settings match the running
service before removing migrated assignments from `stack.env` and `.env`. Keep
non-secret configuration and the cache needed for offline restarts. Restrict
cache and native configuration permissions, and avoid printing rendered Compose
models. Rehearse recovery using the same credential bindings.

Before an image update, quiesce the app and back up its complete configuration
and persistent state. When using Restic, use its native backup and restore
commands. Restore into private isolated storage, compare file bytes and metadata, and check SQLite integrity on a
separate working copy with its WAL/SHM companions. Test the candidate without
external network access and with media mounted read-only. Compare stable library
records and configured integrations before restoring normal writer access.
Retain the prior image and verified recovery point until acceptance. Restore
matching data with the prior image if rollback is needed. Remove only temporary
copies created for the operation; preserve normal encrypted backup retention.
