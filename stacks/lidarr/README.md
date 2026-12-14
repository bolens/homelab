# Lidarr

Music collection manager for Usenet and torrents. Lidarr tracks artists and albums, grabs them from NZB/torrent indexers, and keeps your library organized.

**Website:** https://lidarr.audio/  
**Docs:** https://wiki.servarr.com/lidarr  
**GitHub:** https://github.com/Lidarr/Lidarr  
**Base Docker image:** https://hub.docker.com/r/linuxserver/lidarr
**Releases:** https://github.com/Lidarr/Lidarr/releases  

## Quick start

1. **Shared networks and torrent download volume** (if not already created):
   ```bash
   docker network create usenet
   docker network create torrents
   mkdir -p /mnt/unraid/media/music /mnt/unraid/media/downloads/usenet/completed/music
   ```
   For external volume naming and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
2. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ`, `PUID`, and `PGID`.
   - Confirm `LIDARR_MEDIA_PATH` (default `/mnt/unraid/media`).
3. **Deploy**
   - From this directory:
     ```bash
      docker compose --env-file stack.env up -d --build
     ```
4. **First run**
   - Access Lidarr via Caddy (for example `https://lidarr.home` or `https://lidarr.yourdomain.com`).
   - Configure:
     - **Download client**: NZBGet and/or qBittorrent.
     - **Indexers**: from Prowlarr/NZBHydra 2.
     - **Root folder**: `/data/music`.
     - **NZBGet remote path mapping**: host `nzbget`, remote
       `/downloads/`, local `/data/downloads/usenet/`.
   - Under **Settings → Download Clients**, disable **Completed Download
     Handling**. This leaves releases in NZBGet's `music` category instead of
     importing them directly into the published library.
   - In Picard, load those releases from `/lidarr-intake`, tag them, and
     save/move them to `/music`. Lidarr detects them during its next library
     scan; Navidrome and Soulseek see them only after this move.

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `lidarr:8686`)          |
| **Networks** | `ingress-admin`, `usenet`, `torrents`, plus default                         |
| **Image**  | Patched `ghcr.io/bolens/homelab-lidarr:latest`; optional `LIDARR_IMAGE` override     |
| **Env**    | `TZ`, `PUID`, `PGID`, `LIDARR_MEDIA_PATH`, optional `LIDARR__*` |
| **Storage**| `lidarr_config` → `/config`, `${LIDARR_MEDIA_PATH}` → `/data`; use `/data/music` and `/data/downloads/*` |

## Temporary identification patch

The local image pins Lidarr `3.1.6.5079` and LinuxServer's corresponding
image digest, then replaces only `Lidarr.Core.dll`. The patch prevents a
candidate release with missing artist metadata from aborting the entire
library scan. It also ignores orphaned track-file relations during upgrade
comparison and skips profile initialization when an album has no loaded
artist. Root-folder validation explicitly rejects albums whose artist
relation is absent, preventing incomplete metadata from reaching the import
writer. Valid metadata continues through the normal comparison and import
paths.

The build runs the upstream album-distance tests plus regressions for missing
artist metadata and orphaned track-file relations. Remove `build:` from
`docker-compose.yml`, restore the official image, and delete `Dockerfile` and
`patches/` after an official Lidarr release contains equivalent guards.

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
lidarr.home, lidarr.local {
  tls internal
  reverse_proxy lidarr:8686
}
```

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Infisical secret delivery

An optional Infisical project can own the Lidarr API key and configured download-client,
indexer, notification and metadata credentials. Keep production values in `prod:/`; keep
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

Lidarr and Librarr can run together. Preserve their separate libraries and
manual-import policies when changing images or credentials. An older optional
patched image is not an upgrade for a newer deployed official release.
