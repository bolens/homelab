# ConvertX

Self-hosted online file converter supporting **1000+ formats**: documents (LibreOffice, Pandoc), images (ImageMagick, Vips, HEIF, JPEG XL), video (FFmpeg), e-books (Calibre), 3D (Assimp), and more. Written with TypeScript, Bun and Elysia.

**Website:** https://github.com/C4illin/ConvertX
**Docs:** https://github.com/C4illin/ConvertX#readme
**GitHub:** https://github.com/C4illin/ConvertX
**Docker image:** https://github.com/C4illin/ConvertX/pkgs/container/convertx
**Releases:** https://github.com/C4illin/ConvertX/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `JWT_SECRET` (recommended). Generate with `openssl rand -base64 32`; if unset, the app uses a random UUID (sessions may reset on restart).
2. **Deploy:** `docker compose --env-file stack.env up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **Access:** Open via Caddy (e.g. https://convertx.home or https://convertx.yourdomain.com). Create your account on first visit; then set `ACCOUNT_REGISTRATION=false` in `stack.env` to prevent others from registering.

The stack uses a **named volume** for app data (SQLite, converted files), so it works when deployed from Arcane.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `convertx:3000`) |
| **Network** | `ingress-public` (external), dedicated Caddy-to-service ingress |
| **Image** | `ghcr.io/c4illin/convertx:latest` |
| **Env** | `JWT_SECRET` (recommended); optional `TZ`, `ACCOUNT_REGISTRATION`, `HTTP_ALLOWED`, `LANGUAGE`, `AUTO_DELETE_EVERY_N_HOURS`, etc. |
| **Storage** | Named volume `convertx-data` (database + converted files) |

## Features

- Convert files to many formats (documents, images, video, e-books, 3D, data files).
- Process multiple files at once.
- Password-protected conversions.
- Multiple accounts (disable registration after creating yours).

If you use the service over HTTP (not HTTPS), set `HTTP_ALLOWED=true` or login may fail; behind Caddy with HTTPS leave it `false`.

## Caddy reverse proxy

Example Caddy vhost (e.g. in your Caddyfile):

```
convertx.home, convertx.yourdomain.com {
  reverse_proxy convertx:3000
}
```

Ensure the stack is on `ingress-public` so Caddy can reach `convertx:3000`.

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose and set `JWT_SECRET` (and optional vars) in the project environment.

## Optional Infisical pilot

See the [one-app pilot](../infisical/PILOT.md) for a staged, read-only fetch of
`JWT_SECRET`. Opt in with `docker-compose.infisical.yml` after creating the private
`infisical.env` file. Requires Docker Compose 2.30 or later for raw env-file values.
Preparation and ordinary startup do not contact Infisical.

```bash
docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
# After backup/restore verification and effective-environment comparison:
docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.infisical.yml up -d --no-deps --pull never convertx
```

Keep using both Compose files after adoption. A regular startup without the override
uses the original `stack.env` value. An explicit `environment: JWT_SECRET` also takes
precedence over the fetched file and must be removed from a managed deployment
before adoption. Preserve the existing secret during the pilot to retain sessions.
The raw secret file is plaintext, mode 0600, and remains available during an
Infisical outage. Updating the file alone does not change a running container.

## Reviewed patch-engine image

Converter regressions cover output names, arguments and actual conversion behavior. The ordinary `conversion-regressions` recipe publishes to GHCR; images with enterprise or other restricted recipes belong in Harbor.

`stack.env.example` selects a qualified image through `CONVERTX_IMAGE`. Copy the example to `stack.env` and use the existing preparation workflow, or pass `--env-file stack.env` for Compose interpolation. Leaving the variable unset uses the pinned upstream image in Compose, which keeps supplier updates visible. Promote a tested manifest digest; publishing an image does not deploy it. Keep custom recipe images outside automatic upstream-image replacement.

Before adoption, take a consistent encrypted backup and verify an isolated restore with the matching database engines. Preserve the active deployment owner, credentials, volumes, networks and workers; update only the application image.
