# ArchiveBox

Self-hosted web archive: save full copies of web pages (HTML, screenshots, PDFs, and WARCs) from URLs, bookmarks, and feeds.

**Website:** https://archivebox.io
**Docs:** https://github.com/ArchiveBox/ArchiveBox/wiki
**GitHub:** https://github.com/ArchiveBox/ArchiveBox
**Docker image:** https://hub.docker.com/r/archivebox/archivebox
**Releases:** https://github.com/ArchiveBox/ArchiveBox/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `SEARCH_BACKEND_PASSWORD` (see **Secrets** below).
   - Set `BASE_URL` to the exact browser origin, including `https://`, such as `https://archivebox.example.com`.
   - Optionally set `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` to match your Caddy hostnames.
2. **Deploy:** `docker compose --env-file stack.env up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **Access:** Open via Caddy (e.g. `https://archivebox.home` or `https://archivebox.yourdomain.com`).
4. **Add URLs:** Use the UI, or run CLI commands such as:
   - `docker compose run archivebox add 'https://example.com'`
   - `docker compose run archivebox add --depth=1 'https://news.ycombinator.com'`

The stack includes:

- `archivebox` – main web UI and archiver.
- `archivebox_scheduler` – optional foreground runner for existing scheduled jobs.
- `sonic` – fast full-text search backend.

All state is stored in the `archivebox-data` and `archivebox-sonic-data` named volumes.

The web command explicitly listens on port `8000`, matching Caddy and the health
check. Image defaults may select another port. The scheduler runs existing
schedules with `schedule --foreground`; it does not create a daily schedule or
pass the removed `--update` option. Use the installed image's
`archivebox schedule --help` when adding schedules because CLI options vary
between versions.
The scheduler has no web listener, so its inherited server health check is
disabled. Check its running state and logs separately from the web container.

Before repairing an existing deployment, stop both ArchiveBox writers, back up
every mounted data volume, and verify an isolated restore and SQLite integrity.
Keep the current image during a command-only repair. Verify the web endpoint,
scheduler, database records, and archived files before removing temporary copies.

## Secrets

Generate strong secrets before exposing ArchiveBox publicly:

```bash
# Admin password (set ADMIN_PASSWORD)
openssl rand -base64 32

# Sonic search backend password (set SEARCH_BACKEND_PASSWORD)
openssl rand -hex 24
```

Set the outputs in `stack.env` or in the Arcane project environment.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `archivebox:8000`) |
| **Network** | `ingress-public` for Caddy; private `internal` network for scheduler and Sonic |
| **Images** | `archivebox/archivebox:latest`, `archivebox/sonic:latest` |
| **Env (required)** | `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SEARCH_BACKEND_PASSWORD`, `BASE_URL` |
| **Env (recommended)** | `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` when exposed via Caddy |
| **Env (optional)** | `PUBLIC_INDEX`, `PUBLIC_SNAPSHOTS`, `PUBLIC_ADD_VIEW`, plus additional ArchiveBox options (see docs) |
| **Storage** | Named volumes: `archivebox-data` (ArchiveBox data), `archivebox-sonic-data` (Sonic index) |

## Caddy reverse proxy

Example Caddy vhosts (add to your `Caddyfile`):

```caddy
archivebox.home, archivebox.local {
	tls internal
	reverse_proxy archivebox:8000
}

archivebox.yourdomain.com {
	tls {
		dns cloudflare {env.CLOUDFLARE_API_TOKEN}
	}
	reverse_proxy archivebox:8000
}
```

Ensure ArchiveBox is on `ingress-public` so Caddy can reach `archivebox:8000`.
Use the hostname configured in `BASE_URL` for login and editing, even when Caddy
also serves local aliases. `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` do not replace
the canonical URL.

## URL mismatch and disabled editing

If login shows `base_url mismatch` or edits return `ArchiveBox is running with the
control plane disabled on this host.`, check `BASE_URL` first. Newer ArchiveBox
versions can derive it from legacy `LISTEN_HOST` when it is unset, turning this
stack's bind address into the incorrect canonical URL `http://0.0.0.0:8000`.
Set `BASE_URL` explicitly in the existing `stack.env`, then recreate the web and
scheduler services with the same images after the backup and restore checks above.
Preparation preserves existing environment files, so copying the updated example
does not add the setting to an existing deployment. Keep the existing server
security mode rather than enabling an unsafe replay mode to bypass the warning.

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose and set `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SEARCH_BACKEND_PASSWORD` (and optional vars) in the project environment.

## Reviewed patch-engine image

Extractor output guards reject missing and invalid output while retaining valid artifacts. The ordinary `extractor-output-guards` recipe publishes to GHCR; images with enterprise or other restricted recipes belong in Harbor.

`stack.env.example` selects a qualified image through `ARCHIVEBOX_IMAGE`. Copy the example to `stack.env` and use the existing preparation workflow, or pass `--env-file stack.env` for Compose interpolation. Leaving the variable unset uses the pinned upstream image in Compose, which keeps supplier updates visible. Promote a tested manifest digest; publishing an image does not deploy it. Keep custom recipe images outside automatic upstream-image replacement.

Before adoption, take a consistent encrypted backup and verify an isolated restore with the matching database engines. Preserve the active deployment owner, credentials, volumes, networks and workers; update only the application image.
Use the same image digest for the web and scheduler services. Quiesce both writers for the backup and include the Sonic index and application caches. Rehearse database migrations and read an existing archived artifact before promotion.
