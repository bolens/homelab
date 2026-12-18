# Seerr

[Seerr](https://seerr.dev/) is an open-source media discovery and request manager. It works with **Jellyfin**, **Plex**, or **Emby**, and forwards approved requests to **Radarr** and **Sonarr**.

**Website:** https://seerr.dev/
**Docs:** https://docs.seerr.dev/
**GitHub:** https://github.com/seerr-team/seerr
**Container image:** https://github.com/seerr-team/seerr/pkgs/container/seerr

## `/app/config` bind mount (required for official image)

The image treats a sentinel file **`config/DOCKER`** (present on the default Docker volume layout) as "not bind-mounted". A **host directory** mounted at **`/app/config`** avoids:

> The /app/config volume mount was not configured properly…

This stack mounts **`SEERR_CONFIG_PATH`** → **`/app/config`** (default **`~/.config/seerr`**). If you **copied** data from an old named volume, remove the sentinel and restart or the warning persists:

```bash
sudo rm -f "${SEERR_CONFIG_PATH:-$HOME/.config/seerr}/DOCKER"
docker compose --env-file stack.env restart seerr
```

## Quick start

1. Run `./prepare-stack.sh` (or copy `stack.env.example` → `stack.env` and `caddy_snippet.conf.example` → `caddy_snippet.conf`).
2. Edit `caddy_snippet.conf` with your real hostname(s).
3. **Migrating from the old named volume only:** if you previously used Compose volume `seerr_config`, copy data once before switching (adjust names with `docker volume ls | grep seerr`):

   ```bash
   mkdir -p ~/.config/seerr
   docker run --rm -v seerr_seerr_config:/from:ro -v "$HOME/.config/seerr:/to" alpine cp -a /from/. /to/
   sudo rm -f "$HOME/.config/seerr/DOCKER"
   ```

4. From this directory:
   ```bash
   docker compose --env-file stack.env up -d
   ```
5. Open the app via Caddy and complete the setup wizard. The shared `media-automation` network lets Seerr reach local *arr backends and trusted dashboards such as Homarr reach `http://seerr:5055`. Use public HTTPS or Tailscale URLs across hosts unless you have an explicit service relay. Playback servers need their own shared media-service network if you use their Docker names.
   - Jellyfin: `http://jellyfin:8096`
   - Plex: `http://plex:32400` (see Plex stack docs for token/claim)
   - Radarr: `http://radarr:7878`
   - Sonarr: `http://sonarr:8989`

**Portainer:** Stacks → Add stack → paste `docker-compose.yml`, set env from `stack.env.example` (use **absolute** `SEERR_CONFIG_PATH`), attach to `ingress-public`, `mail-clients` and `media-automation`, deploy.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host ports; reverse-proxy to `seerr:5055`) |
| **Network** | `ingress-public` for Caddy; `mail-clients` for SMTP; `media-automation` for trusted request/automation clients and *arr backends |
| **Image** | `ghcr.io/seerr-team/seerr:v3.5.1`, pinned by digest in `docker-compose.yml` |
| **Storage** | `SEERR_CONFIG_PATH` (default `${HOME}/.config/seerr`) → `/app/config` (SQLite by default; see [database options](https://docs.seerr.dev/extending-seerr/database-config)) |
| **Process user** | Runs as UID **1000** (`node`). If you bind-mount config instead of the named volume, `chown -R 1000:1000` that path. |

Set the **public URL** in Seerr's settings to match the URL users use (e.g. `https://seerr.example.com`) so OAuth and links work behind Caddy.

## Caddy reverse proxy

See `caddy_snippet.conf.example` (placeholder `seerr.example.com`). The main Caddy stack imports `stacks/*/caddy_snippet.conf`.

## Dependencies

- **Caddy** stack for HTTPS and hostname routing.
- Optional but typical: **Jellyfin**, **Plex**, or **Emby**; **Radarr** / **Sonarr** via public HTTPS, Tailscale, or an explicitly shared media-service network.

For outbound email notifications, point Seerr at Postfix `smtp-relay:587` on `mail-clients` from the Seerr UI.

## Optional Gotify request notifications

Create a dedicated `media-requests` Gotify application and configure the native
Gotify agent under Settings, Notifications. Use the HTTPS Gotify server URL,
application token, and priority 5. Useful operator events are approval-needed
requests, failed request processing, new issues and reopened issues. In Seerr 3.5
these flags are `MEDIA_PENDING=2`, `MEDIA_FAILED=16`, `ISSUE_CREATED=256`, and
`ISSUE_REOPENED=2048`, combined as `types=2322`. Disable poster embedding if it is
not needed. Keep library availability/addition notifications in Tautulli, and
service availability in Uptime Kuma, to avoid duplicate alerts.

Record existing settings and request/issue/user counts, back up the private
configuration and SQLite with an application-consistent method, and verify an
isolated restore before changing the native agent. Preserve other notification
agents and media-service settings. Use the Gotify agent's native test button or
`POST /api/v1/settings/notifications/gotify/test` and confirm the dedicated Gotify
receipt. HTTP204 alone confirms only that a test was attempted. This test does
not require creating a media request or an issue. Compare existing records and
unrelated settings afterward, then remove only operation-created backup and
restore copies after acceptance.


## Media automation across hosts

Seerr joins the external `media-automation` bridge. Preparation ensures that
network exists on the deployment host. On one host, use `http://sonarr:8989` and
`http://radarr:7878` when those services share the bridge.

Docker bridge networks are local to each Docker daemon. Creating the same
network name on another host does not connect the bridges or share DNS. Across
hosts, use the services' reachable HTTPS or private endpoints. An existing
private-network relay may also join each local bridge and provide service aliases, letting
Seerr keep its Docker service URLs. Preserve that relay's route and port mapping
in the owning deployment configuration. A relay is a routed connection between
separate bridges, not a shared cross-host Docker network.

Verify connectivity from inside Seerr, including authenticated read-only API
requests to each configured Sonarr and Radarr instance. A hostname resolving or
a healthy Seerr container alone does not prove its media integrations work.
Do not publish extra host ports or move application data just to reuse a Docker
network name.

## Optional Infisical secret cache

Seerr stores application secrets in its mutable `settings.json`, rather than
reading these fields from container environment variables. Preserve the current
values in a dedicated Infisical project at `prod:/`:

- `SEERR_SESSION_SECRET`, `SEERR_VAPID_PRIVATE_KEY`, `SEERR_API_KEY` are required.
- `SEERR_TAUTULLI_API_KEY` and `SEERR_GOTIFY_TOKEN` cover those integrations when configured.
- `SEERR_RADARR_API_KEY` and `SEERR_SONARR_API_KEY` cover the first configured instance of each provider.

Do not rotate these keys during a host move. Preserve the paired public web-push
key, client identity, full settings file and SQLite database in the same backup.
Application-managed user credentials and tokens inside SQLite remain in its
protected backup, rather than being extracted into operator configuration.

```sh
mkdir -m 700 secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --profile OPERATOR_PROFILE \
  --output secrets/seerr-secrets.json.new
python3 stage-infisical-secrets.py --check-cache secrets/seerr-secrets.json.new \
  --settings "${SEERR_CONFIG_PATH}/settings.json"
```

Staging creates a new mode-0600 JSON cache and refuses overwrites. The check
compares each cached field with the application configuration without changing
it or displaying values. A mismatch requires an explicit rotation review or a
new matching restore. It never overwrites a credential changed through the UI.
Promote the verified candidate and use this check in the deployment owner's
startup command. Keep cache access limited to that owner and the check process.
Containers do not need an Infisical operator token, and restarts can use the
local cache without contacting Infisical. Full application recovery still needs
the matching settings file and database backup. Extend the explicit mapping
before centrally managing additional provider instances.

## Host migration and recovery

Stop the source writer before copying `/app/config`. Back up all files, SQLite
and its sidecars, deployment configuration, ingress routes and secret caches.
Restore private isolated copies and compare hashes, permissions, database
integrity, accounts, requests and issues. Rehearse the same pinned image on a
separate working copy with outbound traffic blocked before switching hosts.

Preserve the public application URL, authentication keys, approval settings,
notification agents, provider quality profiles and root folders. On the target,
verify authenticated provider tests, user records and request history before
changing ingress. Bind any necessary cross-host origin port only to the intended
private host interface. Preserve existing relay routes and aliases when adding
Seerr's route. Retain the stopped original data until acceptance, and prevent
normal source-host deployment commands from starting a second writer.

After cutover, verify public API access and a cache-backed recreation, then
compare original records again. If verification fails, stop the target, restore
the original ingress and resume the verified source. Remove only temporary
copies created for the migration after successful verification. Do not delete
unrelated backups, source data or shared networks.

## Outbound email verification

Configure outbound email in Seerr's notification settings. Use a verified SMTP
sender and keep certificate verification enabled. For an external provider, port
465 uses implicit TLS; port 587 uses STARTTLS. The internal Postfix relay is
available on `mail-clients`; choose its configured submission port and TLS policy
explicitly. Do not copy a different application's TLS flags without checking
which transport it uses.

Save the settings and send one native test to the existing administrator's email
address. Confirm actual inbox delivery as well as the application's success
response. Preserve other notification agents and user preferences.

Back up the full config directory and verify SQLite before operational changes.
On normal startup, Seerr's config migrator can rewrite `settings.old.json` with
the same bytes, advancing its modification time. Check its contents and remaining
metadata rather than treating that timestamp alone as lost configuration.
