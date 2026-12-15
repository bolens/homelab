# Jellyfin

Open-source media server for movies, TV shows, and music. Jellyfin serves your media library to web, mobile, and TV apps with no proprietary cloud dependency.

**Website:** https://jellyfin.org/  
**Docs:** https://jellyfin.org/docs/  
**GitHub:** https://github.com/jellyfin/jellyfin  
**Docker image:** https://hub.docker.com/r/linuxserver/jellyfin  
**Releases:** https://github.com/jellyfin/jellyfin/releases  

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ`, `PUID`, and `PGID` to match your host user/group.
   - Confirm media paths (defaults below `/mnt/unraid/media`).
2. **Deploy**
   - From this directory:
     ```bash
     docker compose up -d
     ```
3. **First run**
   - Access Jellyfin via Caddy (see vhost example below).
   - Add libraries pointing to:
     - `/data/tv` for TV shows.
     - `/data/movies` for movies.
     - `/data/music` for music.
     - `/data/audiobooks` for audiobooks.
     - `/data/books` for the scanner-safe Calibre export.

The stack keeps the HTTP UI internal and uses `ingress-public` for Caddy plus `media-services` for trusted media integrations.
An idempotent startup hook ensures the named `/cache` volume remains writable
by the configured `PUID`/`PGID`.

## Upgrading from Jellyfin 10.11

The pinned image retains Jellyfin 10.11.11. A 12.x upgrade migrates the database.
Before upgrading, remove external plugins and correct usernames that differ only
by capitalization. Stop Jellyfin, back up the complete `jellyfin_config`
and `jellyfin_cache` volumes plus Compose/environment configuration, and
verify an isolated restore. Keep the previous image reference with the backup.

Let the first startup finish migration without interruption. A full library
scan is required afterward to restore automatically detected alternative
versions. Keep the compatible existing image when postponing that scan. Check users, libraries, playback, and integrations before
reinstalling compatible plugins. Clients using `/emby/*`, `/mediabrowser/*`,
or legacy authorization need updates.

To roll back, stop Jellyfin and restore the verified pre-upgrade data and
configuration with the previous image. An image downgrade alone cannot
reverse the database migration.

See the [upstream upgrade notes](https://github.com/jellyfin/jellyfin/releases/tag/v12.0).

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host ports; reverse-proxy to `jellyfin:8096`)       |
| **Network**| `ingress-public` plus `media-services`                                  |
| **Image**  | `lscr.io/linuxserver/jellyfin:latest`                                  |
| **Env**    | `TZ`, `PUID`, `PGID`, and the `JELLYFIN_*_PATH` library paths |
| **Storage**| Local config/cache; host media → `/data/{tv,movies,music,audiobooks,books}`; books and audiobooks are read-only |

`/data/books` defaults to `/mnt/unraid/media/kavita-books`, the automated
Calibre Save-to-Disk export. This avoids scanning Calibre's private live
library layout and gives Jellyfin the same normalized copies as Kavita.

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
jellyfin.home, jellyfin.local {
  tls internal
  reverse_proxy jellyfin:8096
}
```

For public access via Cloudflare Tunnel, add e.g. `jellyfin.yourdomain.com` in the public HTTPS section of your Caddyfile and protect it with Cloudflare Access if desired.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Secrets, recovery, and inactive verification

Store configured reusable integration credentials in Infisical and export only
the required keys to a private local cache. Keep cache directories mode `0700`
and files mode `0600`, outside Git. API-client credentials belong in the client
configuration. Adding an arbitrary API-key environment variable to the media
server does not configure native authentication. An API-only client export can be
removed after verification when the server does not consume it.

Preserve the server's native authorization records, account password verifiers,
and sessions. Removing an API key's server-side record revokes the credential.
An existing user session is not a service API key. Migrate client-side copies
without changing the account or issuing an unnecessary password reset.

For an update, back up complete application configuration and cache volumes plus
deployment inputs. Use a consistent stopped-state Restic snapshot and verify a
complete isolated restore. Run the previous and candidate images against separate
restored copies, without external network access. Keep media binds read-only
during verification so startup scans cannot change the source library.

Compare accounts, configured libraries, the complete item catalog, item counts,
and SQLite integrity. Verify authenticated administration, denial of anonymous
administrative access, and bounded delivery of an existing media file. Check GPU
access separately from actual transcoding. Restore both verified data and the
previous compatible image if preservation fails.

Return an intentionally inactive stack to its stopped state after acceptance.
Preserve all named volumes and the pinned deployment wrapper. Remove obsolete
stopped container objects without `-v` before discarding unshared, currently
redownloadable images. A later start must pull the recorded image before
recreation.
