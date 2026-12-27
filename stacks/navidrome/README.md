# Navidrome

Self-hosted music server that indexes a local library and streams through its
web interface or Subsonic-compatible mobile and desktop clients.

**Website:** https://www.navidrome.org/
**Docs:** https://www.navidrome.org/docs/
**GitHub:** https://github.com/navidrome/navidrome
**Docker image:** https://hub.docker.com/r/deluan/navidrome
**Releases:** https://github.com/navidrome/navidrome/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ` to your timezone if different from `America/Denver`.
   - Set `NAVIDROME_MUSIC_PATH` to the existing music directory. Verify the intended filesystem is mounted before preparation or deployment. Compose refuses to create a missing music bind directory.
   - Optionally set `ND_BASEURL`, `ND_LOGLEVEL`, `ND_SCANSCHEDULE`, etc. in `stack.env` (see Navidrome config docs).
2. **Deploy**
   - From this directory:
     ```bash
     docker compose up -d
     ```
   - Or deploy it as an Arcane project and set the same variables in the project **environment**. The `navidrome_data` named volume is created automatically. The music library uses a bind mount from `NAVIDROME_MUSIC_PATH` (default `/mnt/unraid/media/music`), make sure that path exists on the host before deploying.
   - Access Navidrome via Caddy (for example, `https://music.home` or `https://music.yourdomain.com`).
   - Complete the initial setup in the web UI and point Navidrome at your music folder (mounted at `/music` in the container).

This stack uses a **named volume** (`navidrome_data`) for app data and a **bind mount** for music (set `NAVIDROME_MUSIC_PATH` in `stack.env`).

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `navidrome:4533`)       |
| **Network**| `ingress-public` for Caddy; private `media-services` for internal clients |
| **Image**  | Digest-pinned `deluan/navidrome:0.65.0`                                |
| **Env**    | `TZ` optional; `ND_BASEURL`, `ND_LOGLEVEL`, `ND_SCANSCHEDULE`, etc.    |
| **Storage**| Named volume `navidrome_data` (`/data`); music bind-mounted from `${NAVIDROME_MUSIC_PATH:-/mnt/unraid/media/music}` to `/music` |

## Music library path

The music library defaults to `/mnt/unraid/media/music` on the host (bind-mounted read-write to `/music` in the container). Override by setting `NAVIDROME_MUSIC_PATH` in `stack.env`:

```env
NAVIDROME_MUSIC_PATH=/srv/media/music
```

Ensure the host path is readable by the deployed container identity. Preserve existing library ownership and permissions when moving hosts.

Prefer placing Navidrome beside its music library and keeping its database,
artwork and caches on SSD storage. The portable default remains the named data
volume. A host-specific deployment may bind an existing SSD app-data directory
to `/data` after verifying its filesystem and restoring the original state.

## Moving hosts and preserving ingress

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Stop the
source writer, capture its exact image and complete configuration, and back up
all `/data` state through the existing Restic repository. Verify the actual
snapshot, isolated file restore, ownership, hashes and SQLite integrity before
cutover. Preserve native signing properties, accounts, integration sessions,
playlists, annotations and library identities. Keep `/music` unchanged inside
the container, even when its host path changes.

Inventory music in place and hash representative complete audio files. Do not
copy the library into a backup or migration staging tree. Restore verified app
data to the new host and rehearse without production ingress or outbound
integrations before admitting clients. Compare native records before and after
startup and verify authenticated audio range responses against the original
bytes. A healthy container does not establish preservation.

If the proxy stays on another host, explicitly enable `docker-compose.remote.yml`
with `NAVIDROME_TRANSPORT_IP` set to a dedicated private transport address.
Restrict reachability to the intended ingress/client hosts. Retain the existing
TLS and authentication policy. An internal TCP relay on the former host can
preserve `navidrome:4533` on both `ingress-public` and `media-services`, including
clients that address Navidrome by its Docker service name. Do not publish the
relay on the former host. Verify allowed private access, actual bind addresses
and absence of wildcard/IPv6 host publishing. A LAN-only check does not prove
WAN isolation.

Keep the stopped source container, its original data, compatible image and
verified Restic recovery point until acceptance. Disable its automatic restart
before enabling the destination writer. Rollback stops the destination, restores
the original network identity and restart policy, then resumes the compatible
source. After clients have used the destination, verify a fresh consistent
destination backup and restore its current app state onto the source before
resuming, so rollback retains new history and preferences. Remove disposable
restores and staging after acceptance, retaining
required caches and compact recovery receipts. The private deployment source
owns host paths and transport settings. Arcane inventory visibility alone does
not transfer deployment ownership.

Update recurring backup coverage when app data changes hosts. A backup of the
former Docker volume root no longer covers the destination. Use the existing
Restic repository with explicit application-data sources, a consistent SQLite
online backup or quiesced writer, and required configuration/caches. Keep music
out of the snapshot. Verify the destination snapshot and an isolated restore
before retiring the original backup path. Preserve the repository owner's
normal retention policy.

## Infisical credential delivery

Use one project for this stack and `prod:/`. Import configured
`ND_LASTFM_APIKEY` and `ND_LASTFM_SECRET` without rotation and verify exact
read-back. Both credentials must be supplied together. An installation without
configured Last.fm credentials uses an empty environment cache. Empty ordinary
environment assignments carry no credential and may remain unchanged.
Preserve native JWT signing properties and nonempty per-user
integration sessions in the application database and its backups. They may also
be recorded as recovery-only project keys `NAVIDROME_NATIVE_JWT_SECRET`,
`NAVIDROME_NATIVE_PUBLIC_JWT_SECRET` and
`NAVIDROME_NATIVE_LISTENBRAINZ_SESSIONS`. The staging helper excludes these
native recovery fields from the container environment.

Create an owner-only `secrets/` directory, then stage a new cache:

```sh
mkdir -m 700 secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --output secrets/infisical.env
sha256sum secrets/infisical.env | cut -d ' ' -f 1 > secrets/infisical.sha256
chmod 600 secrets/infisical.sha256
```

Use `--profile` if the CLI has a named authenticated profile. Remove the two
migrated credential assignments from ordinary `stack.env` and `.env` inputs
after exact vault and cache verification. Keep the non-secret Last.fm enable
setting. Verify the accepted cache and render the complete deployment offline:

```sh
python3 stage-infisical-secrets.py --check-file secrets/infisical.env \
  --fingerprint-file secrets/infisical.sha256 --nonsecret-env stack.env \
  --nonsecret-env .env
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.infisical.yml config --quiet
```

Deploy with those same Compose files. Add `docker-compose.remote.yml` only when
cross-host transport is required. Preparation fetches no secrets and starts no
containers. Cache files are mode 0600, their parent is mode 0700, and an existing
cache is never overwritten by the staging helper. Refresh into a separate
candidate, compare unchanged credentials and atomically replace the accepted
cache and fingerprint only after verification. Failed fetches leave the old
cache intact. Follow [Infisical delivery](../../documents/INFISICAL-DELIVERY.md).

## Uptime Kuma health checks

You can monitor Navidrome in Uptime Kuma in two ways:

- **Simple HTTP check:** Point a standard HTTP(s) monitor at your Navidrome URL (for example, `https://music.yourdomain.com/`). This is enough for "is it up?" checks.
- **Prometheus metrics path:** If you enable metrics with `ND_PROMETHEUS_ENABLED=true` and set a secret `ND_PROMETHEUS_METRICSPATH` (for example, `/metrics_SOME_SECRET_KEY`), you can:
  - Add a Prometheus scrape job pointing at `navidrome:4533` and that metricspath.
  - Optionally create an HTTP monitor in Kuma that hits the same path through Caddy to ensure the metrics endpoint stays reachable.

## Last.fm scrobbling

To enable Last.fm scrobbling in Navidrome:

Since 0.65.0, Last.fm is no longer a default metadata agent (`ND_AGENTS`
defaults to `deezer,listenbrainz`). Add `lastfm` to `ND_AGENTS` if you also want
Last.fm artist and album metadata.

1. In `stack.env`, set:
   - `ND_LASTFM_ENABLED=true`
   - `ND_LASTFM_APIKEY=<your last.fm api key>`
   - `ND_LASTFM_SECRET=<your last.fm shared secret>`
2. Restart Navidrome from this directory:
   ```bash
   docker compose up -d
   ```
3. In Navidrome web UI, each user must open **Personal Settings** and enable **Scrobble to Last.fm**.
4. Complete the Last.fm authorization page (`Yes, allow access`) and return to Navidrome.

If the scrobble toggle is disabled in Personal Settings, Navidrome is not reading valid `ND_LASTFM_APIKEY`/`ND_LASTFM_SECRET` values yet; check `stack.env` and restart the container.

## Caddy reverse proxy

Example Caddy vhost (SANITIZED example hostnames):

```text
music.home, music.local {
  tls internal
  reverse_proxy navidrome:4533
}
```

In your real setup, use the hostname you expose via Caddy and (optionally) Cloudflare Tunnel (for example, `music.yourdomain.com`) and keep the container on `ingress-public` so Caddy can resolve `navidrome`.
