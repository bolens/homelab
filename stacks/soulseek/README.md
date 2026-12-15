# Soulseek (slskd)

Self-hosted Soulseek client stack using [slskd](https://github.com/slskd/slskd): web UI, API, and background Soulseek connectivity in one container.

**Website / repo:** https://github.com/slskd/slskd  
**Docs:** https://github.com/slskd/slskd/blob/master/docs/config.md  
**Docker image:** https://hub.docker.com/r/slskd/slskd  

## Quick start

1. Run `./prepare-stack.sh` from this directory (creates local config and
   ensures `ingress-public`, `media-automation`, and the private `media-services` network).
2. Edit `stack.env`:
   - Set `SLSKD_SLSK_USERNAME` and `SLSKD_SLSK_PASSWORD`.
   - Set `SLSKD_USERNAME` and `SLSKD_PASSWORD` for the slskd web UI/API login.
   - Optionally change `SLSKD_SLSK_LISTEN_PORT` (default `50300`).
   - Set `SLSKD_DOWNLOADS_PATH` to your preferred host path for completed downloads.
   - Set `SLSKD_SHARED_MUSIC_PATH` (default `/mnt/unraid/media/music/`) and keep `SLSKD_SHARED_DIR=/music` to publish your library as a share.
3. If you expose Soulseek to remote peers, forward the same TCP/UDP listen port (`50300` by default) from your router/firewall to this Docker host.
4. Replace the placeholder hostname in `caddy_snippet.conf` and reload Caddy.
5. Deploy:

   ```bash
   docker compose up -d
   ```

6. Open the UI via Caddy, for example `https://soulseek.example.com` (replace with your real, local config hostname).

## Configuration

| Item | Details |
| ---- | ------- |
| **Access** | Web UI/API via Caddy to `soulseek:5030` |
| **Networks** | `ingress-public` for Caddy; `media-automation` for Lidarr; private `media-services` for Explo and trusted library clients |
| **Image** | `slskd/slskd:0.26.2` pinned by digest in Compose |
| **Peer port** | `SLSKD_SLSK_LISTEN_PORT` published as TCP+UDP (default `50300`) |
| **Storage** | `soulseek_app` → `/app`, `${SLSKD_DOWNLOADS_PATH}` → `/downloads`, `${SLSKD_SHARED_MUSIC_PATH}` → `/music`, `soulseek_incomplete` → `/incomplete` |
| **Env** | `SLSKD_SLSK_USERNAME`, `SLSKD_SLSK_PASSWORD`, `SLSKD_USERNAME`, `SLSKD_PASSWORD`, `SLSKD_API_KEY`, `SLSKD_SLSK_LISTEN_PORT`, `SLSKD_DOWNLOADS_PATH`, `SLSKD_SHARED_MUSIC_PATH`, `SLSKD_SHARED_DIR`, `SLSKD_FORCE_SHARE_SCAN`, `SLSKD_HEADLESS`, `SLSKD_REMOTE_CONFIGURATION`, `SLSKD_REMOTE_FILE_MANAGEMENT`, optional `PUID`/`PGID` |

## Infisical credentials

Optional file delivery keeps the five credentials in a dedicated Infisical project
at `prod:/`. Import the current values without rotating them. Keep non-secret
settings in `stack.env`. Use a project-scoped reader identity for unattended
refreshes and protect its bootstrap credentials outside the container and Git.

With an authenticated Infisical CLI and Compose 2.30 or later, stage a fresh file
inside an owner-only directory. The helper refuses existing output files, missing
or extra keys, duplicate names and multiline values. It never deploys a container.

```bash
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id YOUR_PROJECT_ID --output /private/soulseek/infisical.env.candidate
```

Verify all five values match the running container privately. Back up the owning
configuration and persistent state, restore isolated copies, and verify files and
SQLite integrity before changing the deployment. Install the candidate as
`infisical.env` with mode 0600. Remove the five credential assignments from
`stack.env`, `.env` mirrors and explicit Compose `environment` entries. Explicit
`environment` values override env files. Preparation preserves these files and
does not fetch secrets or create the cache.

Validate the complete effective environment privately, then deploy only Soulseek:

```bash
docker compose -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.infisical.yml \
  up -d --no-deps --pull never soulseek
```

Pull the reviewed image before the deployment command when upgrading. Use both
Compose files for subsequent operations. A managed deployment must update its
actual owning source instead of starting a second stack from this example.
Check web authentication, automation API access, Soulseek login, shares, downloads
and database integrity. A local cache supports restart without contacting
Infisical. Refresh stages a new candidate and requires a verified replacement and
container recreation to take effect. Failed fetches leave the deployed cache
unchanged. For rollback, restore the verified configuration and state with the
prior compatible image and confirm authentication and data recovery. Remove only
operation-created backup and restore copies after successful verification.

## Upgrade notes

[slskd 0.26.2](https://github.com/slskd/slskd/releases/tag/0.26.2) fixes queue
handling, updates dependencies and restricts diagnostic endpoints. Application
memory dumps now require explicit opt-in.

[slskd 0.26.1](https://github.com/slskd/slskd/releases/tag/0.26.1) enables disk
logging by default with 14-day retention. Logs use the persistent `/app` volume.
To disable disk logging, set `logger.no_disk: true` in your slskd YAML configuration.

## Caddy reverse proxy

Use `caddy_snippet.conf.example` (placeholder hostnames only) and copy to `caddy_snippet.conf` via `./prepare-stack.sh`.

Default internal route:

```text
soulseek.home, soulseek.local {
  tls internal
  reverse_proxy soulseek:5030
}
```

## Portainer

Create a stack from this directory, ensure `stack.env` exists (run `./prepare-stack.sh` first), then deploy. Keep Caddy as the HTTP entrypoint; do not publish `5030` on the host.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.
