# RomM

Self-hosted ROM manager: scan, enrich with metadata, browse, and play games in the browser via EmulatorJS. Supports 400+ platforms, multi-disk games, mods, and optional metadata from IGDB, Screenscraper, MobyGames, SteamGridDB, and RetroAchievements.

**Homepage:** https://romm.app  
**Docs:** https://docs.romm.app/latest/  
**GitHub:** https://github.com/rommapp/romm  
**Docker:** https://hub.docker.com/r/rommapp/romm  

Access via Caddy at **https://romm.yourdomain.com** (or your configured hostname).

## Quick start

1. **Config**
   - Copy `stack.env.example` → `stack.env`.
   - Set `ROMM_AUTH_SECRET_KEY` (e.g. `openssl rand -hex 32`), `MARIADB_ROOT_PASSWORD`, `MARIADB_PASSWORD`, and `ROMM_BASE_URL` to match your Caddy hostname.
   - RomM requires a `config.yml` in its config directory. Copy the [upstream example](https://github.com/rommapp/romm/blob/master/examples/config.example.yml) into the `romm_config` volume after first run, or bind-mount a host directory (see **Library and config** below).
2. **Deploy:** From the stack directory run `docker compose up -d`.
3. **First run:** Create an admin user in the web UI. Then add `config.yml` to `/romm/config` (e.g. `docker cp config.yml romm:/romm/config/`) or bind-mount your config and restart.
4. **Library:** By default the stack uses a named volume `romm_library` for ROMs. For large collections, bind-mount a host path in `docker-compose.yml` (e.g. `- /path/to/your/roms:/romm/library`) and follow RomM's [folder structure](https://docs.romm.app/latest/Getting-Started/Folder-Structure/).

**Arcane:** Create an Arcane project → paste `docker-compose.yml` → set env vars from `stack.env` (or mount `stack.env`). Ensure `config.yml` is present in the config volume or bind-mounted before relying on scans.

## Library and config

- **Library:** Default path inside the container is `/romm/library`. The default compose uses a named volume `romm_library`. To use a host directory instead, replace the `romm_library` volume with a bind mount, e.g. `- /path/to/roms:/romm/library`. Ensure the host path is readable and writable by the container user (rommapp/romm typically runs as UID 1000); e.g. `chown -R 1000:1000 /path/to/roms` if needed.
- **Config:** RomM expects `config.yml` at `/romm/config/config.yml`. After first start you can copy a file in: `docker cp config.example.yml romm:/romm/config/config.yml`, or add a bind mount for the config directory and place `config.yml` there.
- **Assets:** Saves and other assets are stored in the `romm_assets` volume (or bind-mount a path to `/romm/assets`).

## Secrets

Generate and set in `stack.env` (do not commit):

```bash
# ROMM_AUTH_SECRET_KEY
openssl rand -hex 32

# MariaDB passwords (use different values for root and app user)
openssl rand -base64 24
```

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `romm:8080`) |
| **Network** | `romm` internal DB; `ingress-public` for Caddy; `mail-clients` for SMTP |
| **Images** | `rommapp/romm:5.4.1`, `mariadb:13.0.2`, both digest-pinned |
| **Env (required)** | `ROMM_AUTH_SECRET_KEY`, `MARIADB_ROOT_PASSWORD`, `MARIADB_PASSWORD`, `ROMM_BASE_URL` |
| **Env (optional)** | `TZ`; metadata API keys (IGDB, Screenscraper, etc.) – see [RomM env docs](https://docs.romm.app/latest/Getting-Started/Environment-Variables/) |
| **Storage** | Named volumes: `romm_mysql12_data`, `romm_resources`, `romm_data`, `romm_config`, `romm_library`, `romm_assets`; optionally bind-mount library/config/assets |

## Caddy reverse proxy

Add a site block for the RomM hostname (e.g. `romm.yourdomain.com`):

```
romm.yourdomain.com {
	reverse_proxy romm:8080
}
```

Use the same hostname in `ROMM_BASE_URL`.

## Health and monitoring

RomM exposes `/api/heartbeat` internally. Use an HTTP check to the app URL (e.g. `https://romm.yourdomain.com`) in Uptime Kuma.

## Email / SMTP (optional)

RomM can send email notifications (e.g. when scans complete). Configure SMTP in `config.yml` (see [RomM config docs](https://docs.romm.app/latest/Getting-Started/Configuration/)). For the shared Postfix relay:

- **Host:** `smtp-relay` (ensure RomM is on `mail-clients`)
- **Port:** `587`
- **From:** `romm@yourdomain.com` (must match Postfix `ALLOWED_SENDER_DOMAINS`)

For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`. All emails appear in the Mailpit web UI. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Optional: metadata providers

For richer metadata and artwork, sign up for API keys and add them to `stack.env` (see [RomM metadata providers](https://docs.romm.app/latest/Getting-Started/Metadata-Providers/)): IGDB, Screenscraper, MobyGames, SteamGridDB, RetroAchievements.

## Database upgrades

The Compose database image is digest-pinned MariaDB 13.0.2. Existing MariaDB 12 installations must follow the [major upgrade and rollback procedure](../../documents/MARIADB-UPGRADES.md) before deployment. Keep the existing volume keys, including their `12` suffix.

Use the existing Restic repository for app-data backups of `romm_mysql12_data`, `romm_resources`, `romm_data`, `romm_config`, `romm_assets`, replacement app-data binds, and private configuration. Verify the actual snapshot and an isolated native database restore before updating. Keep the `romm_library` media original in place and verify its inventory and hashes without creating backup copies. See [backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Check login, platform/ROM counts, metadata, artwork, assets and a known game without triggering a bulk library scan.

## Optional Infisical delivery

The default Compose file still supports ordinary local configuration. For Infisical,
use a dedicated project with unchanged credentials in `prod` at `/`. The helper's
`REQUIRED` and `ALLOWED` sets define the accepted keys. Import existing values
privately and verify exact read-back before changing delivery. Keep database URLs,
passwords, signing keys and encryption keys unchanged. This migration does not
move application-managed credentials out of the application's database.

Stage an owner-only local cache using an authenticated Infisical CLI:

```sh
install -d -m 700 secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id YOUR_PROJECT_ID --output secrets/infisical.env
```

The helper refuses to overwrite a cache. Stage a replacement at another private
path when refreshing. After verifying the staged values against the original
credentials, record `sha256sum secrets/infisical.env` in a private
`secrets/infisical.sha256` file containing only the digest, mode `0600`. Remove
those credential assignments from `stack.env` and `.env`, including blank entries.
Leave nonsecret settings in `stack.env`. Never commit either cache or fingerprint.

Before each lifecycle action, check the local cache offline and use both env
inputs and the opt-in override in this order:

```sh
python3 stage-infisical-secrets.py --check-file secrets/infisical.env \
  --fingerprint-file secrets/infisical.sha256 --nonsecret-env stack.env --nonsecret-env .env
# Continue only if the check succeeds. Preserve any other owning overrides.
docker compose --env-file secrets/infisical.env --env-file stack.env \
  -f docker-compose.yml -f docker-compose.infisical.yml up -d
```

The cache uses Compose's quoted dotenv syntax. Do not switch it to `format: raw`
or source it in a shell. Block startup when it is missing, changed or shadowed.
Restarts use this local cache and do not require Infisical availability or deliver
an Infisical operator token to the application. Keep cache recovery in the private
Restic app-data scope. Remove disposable restore and dump staging after verified
completion while preserving normal snapshot retention.
