# Prowlarr

Indexer manager and proxy for Usenet and torrents. Prowlarr manages indexers centrally and syncs them to Sonarr, Radarr, Lidarr, Readarr, and other *arr apps.

**Website:** https://prowlarr.com/  
**Docs:** https://wiki.servarr.com/prowlarr  
**GitHub:** https://github.com/Prowlarr/Prowlarr  
**Docker image:** https://hub.docker.com/r/linuxserver/prowlarr  
**Releases:** https://github.com/Prowlarr/Prowlarr/releases  

## Quick start

1. **Shared networks** (if not already created):
   ```bash
   docker network create usenet
   docker network create torrents
   ```
   For external networks/volumes and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
2. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ`, `PUID`, and `PGID`.
3. **Deploy**
   - From this directory:
     ```bash
     docker compose up -d
     ```
4. **First run**
   - Access Prowlarr via Caddy (for example `https://prowlarr.home` or `https://prowlarr.yourdomain.com`).
   - Add your Usenet and torrent indexers (Newznab/Torznab).
   - Configure app sync for Sonarr/Radarr/Lidarr/Readarr.

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `prowlarr:9696`)        |
| **Networks** | `ingress-admin`, `usenet`, `torrents`, plus default                         |
| **Image**  | `lscr.io/linuxserver/prowlarr:latest`                                  |
| **Env**    | `TZ`, `PUID`, `PGID`                                                   |
| **Storage**| `prowlarr_config` → `/config`                                          |

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
prowlarr.home, prowlarr.local {
  tls internal
  reverse_proxy prowlarr:9696
}
```


## Librarr

[Librarr](../librarr/README.md) can query this stack at
`http://prowlarr:9696` on `media-automation`. Configure that URL and the Prowlarr
API key privately in Librarr. Enable the relevant book/audiobook/manga categories.
Keep the connection one-way: adding Librarr back as a Prowlarr indexer creates a
search loop. Direct ebook downloads remain in Librarr.

## Infisical secret delivery

An optional Infisical project can own the Prowlarr API key and configured indexer,
application and proxy credentials. Keep production values in `prod:/`; keep committed
examples as placeholders.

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
