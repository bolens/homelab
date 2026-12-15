# Emby

Media server for movies, TV shows, and music. Emby serves your library to web, mobile, and TV apps and supports hardware-accelerated transcoding.

**Website:** https://emby.media/  
**Docker image:** https://hub.docker.com/r/linuxserver/emby  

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
   - Access Emby via Caddy (see vhost example below).
   - Add libraries pointing to:
     - `/data/tv` for TV shows.
     - `/data/movies` for movies.
     - `/data/music` for music.
     - `/data/audiobooks` for audiobooks.
     - `/data/books` for the scanner-safe Calibre export.

## NVIDIA GPU transcoding

This stack requests access to your NVIDIA GPU using Docker's device reservations (similar to the `ollama` stack):

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

To use it:

1. Install the NVIDIA driver and NVIDIA Container Toolkit on the host.
2. Verify `nvidia-smi` works on the host.
3. Verify Docker can see the GPU, e.g.:
   ```bash
   docker run --rm --gpus all nvidia/cuda:12.3.0-base-ubuntu22.04 nvidia-smi
   ```
4. In the Emby web UI, go to **Playback → Transcoding** and enable hardware-accelerated transcoding (select the NVIDIA option).

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host ports; reverse-proxy to `emby:8096`)           |
| **Network**| `ingress-public` plus `media-services`                                  |
| **Image**  | `lscr.io/linuxserver/emby:latest`                                      |
| **Env**    | `TZ`, `PUID`, `PGID`, and the `EMBY_*_PATH` library paths |
| **Storage**| `emby_config` → `/config`; host media → `/data/{tv,movies,music,audiobooks,books}`; books and audiobooks are read-only |

`/data/books` defaults to `/mnt/unraid/media/kavita-books`, the automated
Calibre Save-to-Disk export. Do not point Emby at the live Calibre library:
that tree is managed with `metadata.db` and is not the shared scanner format.

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
emby.home, emby.local {
  tls internal
  reverse_proxy emby:8096
}
```

For public access via Cloudflare Tunnel, add e.g. `emby.yourdomain.com` in the public HTTPS section of your Caddyfile and protect it with Cloudflare Access if desired.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Secrets, recovery, and inactive verification

Store configured reusable integration credentials in Infisical and export only
the required keys to a private local cache. Keep cache directories mode `0700`
and files mode `0600`, outside Git. API-client credentials belong in the client
configuration. Adding an arbitrary API-key environment variable to the media
server does not configure native authentication.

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
