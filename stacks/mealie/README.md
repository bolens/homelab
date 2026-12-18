# Mealie

Self-hosted recipe manager and meal planner: import recipes from URLs, plan meals, generate shopping lists, and organize cookbooks.

**Website:** https://mealie.io
**Docs:** https://docs.mealie.io/
**GitHub:** https://github.com/mealie-recipes/mealie
**Docker image:** https://github.com/mealie-recipes/mealie/pkgs/container/mealie
**Releases:** https://github.com/mealie-recipes/mealie/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - If using Caddy (or another reverse proxy), set `BASE_URL` to your full Mealie URL (e.g. `https://mealie.yourdomain.com`).
   - Set `ALLOW_SIGNUP=true` only until you create your account, then set to `false`.
   - Set `TZ` if different from America/Denver.
2. **Deploy:** `docker compose --env-file stack.env up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **First run:** Open the web UI via Caddy, create your account, then set `ALLOW_SIGNUP=false` and redeploy.

The stack uses a **named volume** `mealie_data` so it works when deployed from Arcane's Compose editor.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `mealie:9000`) |
| **Network** | `ingress-public`, Caddy can reverse-proxy to `mealie:9000` |
| **Image** | ghcr.io/mealie-recipes/mealie, digest-pinned in `docker-compose.yml` |
| **Env** | `BASE_URL` recommended when behind HTTPS; `ALLOW_SIGNUP`; optional `DB_ENGINE` (sqlite/postgres) |
| **Storage** | Named volume: `mealie_data` (SQLite DB, uploads, backups) |

## Caddy

Point your Caddy vhost at `http://mealie:9000`. Set `BASE_URL` to your public URL so login and API calls work correctly.

## Optional: PostgreSQL

For PostgreSQL, set `DB_ENGINE=postgres` and add `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_SERVER`, `POSTGRES_PORT`, `POSTGRES_DB`, plus a postgres service and volume. Use a strong random value for `POSTGRES_PASSWORD`, for example:

```bash
openssl rand -hex 32
```

See [Mealie backend config](https://docs.mealie.io/documentation/getting-started/installation/backend-config/) for details.

## Native Authentik SSO and private secret delivery

Configure a confidential authorization-code client with PKCE and the strict callback
`https://mealie.example.com/login`. Request `openid email profile`. Restrict the
client to the intended existing owner, and verify its `email_verified` claim and
email match that owner before the first login. Keep `OIDC_SIGNUP_ENABLED=false`,
`ALLOW_PASSWORD_LOGIN=true` and `OIDC_AUTO_REDIRECT=false`. Leave group/admin
mapping unset to preserve local permissions. See the optional settings in
`stack.env.example` and the [upstream OIDC guide](https://mealie.io/documentation/getting-started/authentication/oidc-v2/).

For additional household members, create separate OIDC users in the intended
Mealie household with administrator, management and invitation permissions
disabled. Keep automatic Mealie signup disabled. Permit only the approved
identities in the identity provider, require verified upstream email, and test
that household access does not grant access to unrelated applications. Preserve
the owner's existing identity link rather than linking another person's account
to it by email. Each member must complete their own provider consent and a real
sign-in before that member's setup is considered verified.

Back up the complete data volume and effective deployment configuration, then
verify an isolated restore, SQLite integrity, original records and user files.
Record the original owner ID, password hash, household and permissions. After
migration, verify a fresh SSO callback, reload and those same records. Do not
accept a newly created empty account as successful migration.

Mealie generates `.secret` and `.session_secret` in `/app/data`. Its settings
constructor gives these file values priority over environment variables. Import
the original 64-character hexadecimal values into a dedicated Infisical project
as `MEALIE_SECRET` and `MEALIE_SESSION_SECRET`, without rotating them. Add the
client credential as `OIDC_CLIENT_SECRET`. Use a project-only Viewer identity
with a private bootstrap file outside Git and the app container.

With an existing owner-only parent directory, explicitly stage a new candidate:

```sh
python3 ../infisical/stage-app-secrets.py --app mealie \
  --credentials /private/mealie/reader.json --output /private/mealie/candidate
```

The reader JSON uses `url`, `project_id`, `environment`, `secret_path`, `client_id`
and `client_secret`, as described in the [Infisical stack](../infisical/README.md).
Verify both signing files against the originals before installing the candidate.
Set `MEALIE_SECRETS_DIR` to the installed private cache and include
`docker-compose.infisical.yml` with the base Compose file. Require Compose 2.30 or
later for raw env files. Keep the cache parent private and the signing files mode
`0600`, owned by the actual app UID so the read-only mounts remain readable.
The original volume files remain beneath the mounts for rollback.

Use the same override and cache for subsequent recreations. Startup makes no
Infisical request. Refreshes create separate candidates and never overwrite the
active cache. Preparation does not fetch secrets, create signing files or start
containers. Missing caches must fail, rather than generate new keys.

## Native email verification

Set `BASE_URL` to the canonical public HTTPS origin so test, invitation and
recovery links use the right site. Configure the actual SMTP service: `SSL` uses
implicit TLS, commonly port 465; `TLS` uses STARTTLS, commonly port 587. The
installed version requires SMTP user/password fields with either encrypted
strategy. Use `NONE` only for an explicitly intended private relay hop, with
outbound TLS handled by that relay. Never disable certificate validation to make
a test pass. An external relay needs deliberate network membership in the owning
deployment; the base example adds none.

From Admin Settings, send one native test to the existing owner. Confirm both
the app result and actual inbox receipt, including the public link. A ready
configuration or SMTP acceptance alone does not prove delivery. Preserve existing
mail transport and sender settings when enabling SSO. Keep SMTP credentials in
private runtime configuration or the matching Infisical cache.

## Upgrading from 3.25.x

Review the [release notes](https://github.com/mealie-recipes/mealie/releases/tag/v3.30.0)
and every pending Alembic migration before updating. The 3.25.1 to 3.30.0 path
adds schema, backfills recipe images and durations, clears obsolete organizer
joins, and imports custom AI prompt files into database records. For a populated
instance, verify those transformations against the original data. An empty
recipe collection does not remove the need to preserve users, households,
reference data, settings, signing keys and profile files.

Rehearse the candidate against a complete restored copy without outbound network
or published ports. Check SQLite integrity and foreign keys, every protected
original column/record projection, signing bytes and user files. Record the
expected migration head and distinguish intentional added schema or seed rows
from missing original data. Keep the prior compatible image and full backup until
fresh sign-in, reload and native mail delivery pass. Rollback restores both the
old database/files and matching configuration, rather than running the old image
against an upgraded schema.

Authentik's default email mapping can assert `email_verified=false`. Keep Mealie's
verification requirement enabled. If a local IdP needs an explicit attestation,
first prove control of the exact mailbox and scope the mapping to the confirmed
identity/address and this client. A changed identity or address must not inherit
that attestation. Do not change a global email mapping or enable unrestricted
signup to bypass the check.
