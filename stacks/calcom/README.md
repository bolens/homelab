# Cal.com

Self-hosted open-source scheduling platform. Lets users share booking links, configure availability, and manage appointments without relying on Calendly or similar SaaS tools. Backed by PostgreSQL and Redis.

**Website:** https://cal.com  
**Docs:** https://cal.com/docs/self-hosting/docker  
**GitHub:** https://github.com/calcom/cal.com  
**Docker Hub:** https://hub.docker.com/r/calcom/cal.com  

## Quick start

1. **Env:** Copy `stack.env.example` → `stack.env`. Set a strong `POSTGRES_PASSWORD`, update `DATABASE_URL` / `DATABASE_DIRECT_URL` with the same password, and generate separate `NEXTAUTH_SECRET`, `CALENDSO_ENCRYPTION_KEY`, `CAL_SIGNATURE_TOKEN` and VAPID keys (commands in the file).
2. **Create external volumes** (first deploy only):
   ```bash
   docker volume create calcom_calcom_pg18_data
   docker volume create calcom_calcom_redis_data
   ```
3. **Deploy:** `docker compose up -d` (or from Arcane).
4. **Access:** Via Caddy at **https://calcom.example.com**. Create your admin account on first visit.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (reverse proxy to `calcom:3000`) |
| **Network** | `ingress-public` for Caddy; `mail-clients` for Mailpit; private default network for DB/Redis |
| **Database** | PostgreSQL 18 (`calcom-db`) – data in `calcom_calcom_pg18_data` volume |
| **Cache** | Redis 8 (`calcom-redis`) – data in `calcom_calcom_redis_data` volume |
| **Image** | `calcom/cal.com:latest` digest-pinned to the published 6.2.0 image |

## Key env vars

| Variable | Purpose |
|----------|---------|
| `POSTGRES_PASSWORD` | DB password – generate: `openssl rand -hex 32` |
| `DATABASE_URL` | Full Postgres connection URL (must match password above) |
| `DATABASE_DIRECT_URL` | Direct connection URL (same as `DATABASE_URL` for self-hosted) |
| `NEXTAUTH_SECRET` | Session signing key |
| `NEXTAUTH_URL_INTERNAL` | Server-side NextAuth calls; keep `http://localhost:3000` so the calls NextAuth routes through it stay inside the container |

Page rendering still fetches `/api/auth/*` from the public URL, and that variable
does not change this. If an authentication gate such as the NetBird Authentik
guard sits in front of the hostname, exempt `/api/auth/*` from it. Otherwise every
render logs `CLIENT_FETCH_ERROR`. Cal.com authenticates those endpoints itself.
| `CALENDSO_ENCRYPTION_KEY` | Encrypts stored integration credentials. Preserve it during migration |
| `CAL_SIGNATURE_TOKEN` | Signs internal deployment keys – generate: `openssl rand -hex 32` |
| `NEXT_PUBLIC_VAPID_PUBLIC_KEY` | Web push public key – generate: `npx web-push generate-vapid-keys` |
| `VAPID_PRIVATE_KEY` | Web push private key (from same command) |

## Dependencies

- **PostgreSQL 18** – bundled as `calcom-db`
- **Redis 8** – bundled as `calcom-redis`
- **Caddy** – reverse proxy (external `ingress-public` network)

## Health / monitoring

Healthcheck polls `http://127.0.0.1:3000` every 30 s with a 60 s start period (Cal.com takes ~30–60 s to finish Prisma migrations on first boot). Uptime Kuma: check `https://calcom.example.com`, expect HTTP 200 or redirect.

## Updates and recovery

The dependency images are digest-pinned PostgreSQL 18.6-alpine and Redis 8.12.1-alpine. Keep the external volume identities, including the `pg18` suffix. Major database upgrades require a separate verified migration. Preserve the custom `homelab-entrypoint.sh` hostname rewrite and existing SMTP settings. Set the public URL variables to the hostname in the Caddy example.

Use the existing Restic repository for configuration, the encryption key, database credentials, PostgreSQL dumps/data and Redis state. Verify the actual snapshot and an isolated native restore before updating. Compare users, event types, bookings and integration records before and after. Restore with the prior compatible image and preserved encryption key if verification fails. See [backup and recovery](../../documents/BACKUP-AND-RECOVERY.md).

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
