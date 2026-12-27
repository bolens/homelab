# Linkwarden

Self-hosted bookmark manager and link aggregator: save links, archive pages, organize with collections, full-text search.

**Website:** https://linkwarden.app
**Docs:** https://docs.linkwarden.app
**GitHub:** https://github.com/linkwarden/linkwarden
**Docker image:** https://github.com/linkwarden/linkwarden/pkgs/container/linkwarden
**Releases:** https://github.com/linkwarden/linkwarden/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Generate and set `NEXTAUTH_SECRET`, `POSTGRES_PASSWORD`, and `MEILI_MASTER_KEY` (see **Generating keys and secrets** below).
   - If using Caddy or a public URL, set `NEXTAUTH_URL` to `https://your-domain.com/api/v1/auth`.
2. **Deploy:** `docker compose --env-file stack.env up -d` (compose needs env vars for substitution; or deploy it as an Arcane project and set the same vars in the project environment).
3. **First run:** Open Linkwarden via Caddy, register the first user (that user becomes admin).

## Generating keys and secrets

Run these and set the outputs in `stack.env`:

```bash
# NEXTAUTH_SECRET – NextAuth JWT/session signing
openssl rand -base64 32

# POSTGRES_PASSWORD – Postgres DB password
openssl rand -base64 24

# MEILI_MASTER_KEY – Meilisearch API key (hex)
openssl rand -hex 24
```

Set each variable to the corresponding output. See `stack.env.example` for variable names.

**Arcane:** This definition requires its referenced `stack.env` file at the deployment location. Environment-panel values alone do not supply that file. Use the same reviewed interpolation inputs as the CLI deployment.
The stack uses **named volumes** (`lw_pg18data`, `lw_data`, `lw_meili_151_data`) so it works when deployed from Arcane's Compose editor.

## Configuration

| Item | Details |
|------|---------|
| **Port** | 3000 through Caddy; no host HTTP port |
| **Network** | `ingress-public` for Caddy; `mail-clients` for SMTP; private `internal` for Postgres/Meilisearch |
| **Images** | Linkwarden 2.16.3, PostgreSQL 18.6 Alpine, Meilisearch 1.60.0; all digest-pinned |
| **Env** | `NEXTAUTH_SECRET`, `POSTGRES_PASSWORD`, `MEILI_MASTER_KEY` required; `NEXTAUTH_URL`, `TZ` optional |
| **Storage** | Named volumes: `lw_data` (screenshots, PDFs, profile photos), `lw_pg18data`, `lw_meili_151_data` |

Linkwarden connects to its private search service at
`http://linkwarden-meilisearch:7700`. Keep this unique hostname when other
Meilisearch instances share an external network with Linkwarden.

Changing the Meilisearch image needs the database migration described in the
[Meilisearch upgrade steps](../meilisearch/README.md#upgrades). Stop Linkwarden
as well as its search service before the backup, and compare its database
record counts before and after the migration.

## Infisical delivery

Optional interpolation delivery preserves `NEXTAUTH_SECRET`, `POSTGRES_PASSWORD`,
`MEILI_MASTER_KEY` and the exact effective `DATABASE_URL`. Import those four
existing values into a dedicated Infisical project, environment `prod`, path `/`.
Store the signing secret and database password as UTF-8 base64 under
`NEXTAUTH_SECRET_BASE64` and `POSTGRES_PASSWORD_BASE64`. Keep `MEILI_MASTER_KEY` and
`DATABASE_URL` under their original names. Encoding preserves significant boundary
whitespace that secret importers may trim. The staging helper decodes the two
encoded values into their original environment names without trimming them.
Do not rotate credentials or reconstruct an existing database URL during adoption.

Authenticate the Infisical CLI and stage a new candidate in an owner-only directory:

```sh
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id YOUR_PROJECT_ID --output /private/linkwarden/cache.env.candidate
```

The helper checks the exact key set, rejects multiline/empty values, and writes a
new mode-0600 Compose interpolation file. It refuses existing destinations and
never deploys containers. Use a project-scoped reader identity for unattended
staging, with its bootstrap credentials protected outside the stack and Git.

Back up and restore-verify configuration, PostgreSQL, archives and search data
before adoption. Compare all four staged values with the actual running services
privately. Install the verified candidate as `infisical.env`, mode 0600. Remove
all migrated assignments from `stack.env`, `.env` mirrors, and explicit secret
values in managed Compose sources. Preserve non-secret settings.

```sh
docker compose --env-file infisical.env --env-file stack.env \
  -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
# After the backup and preservation checks, recreate only the affected services.
```

Use both env inputs and Compose files for subsequent operations. The cache is an
interpolation input, not a container env file. The override supplies the password
to PostgreSQL, the search key to Meilisearch, and the signing/search keys and exact
URL to Linkwarden. A managed deployment must update its actual owning source and
wrapper instead of starting a duplicate stack from this example.

Preparation preserves existing env files and never fetches secrets. Restarts and
recreation use the local cache without contacting Infisical. A failed fetch
leaves the deployed cache unchanged. Refreshing a cache requires a verified
replacement and scoped recreation to take effect.

## Backup and acceptance

Record image IDs, deployment ownership, mounts, complete effective environments,
account/bookmark/collection records, archive file hashes and search settings,
document counts and keys. Quiesce Linkwarden and its workers before stopped-volume
copies of PostgreSQL and Meilisearch. Back up the complete configuration, cache
and every persistent mount, including PostgreSQL's parent mount if present.

Restore into isolated storage and compare file contents and permissions. Use the
original compatible images to read PostgreSQL and search data before rehearsing
the candidate images on separate working copies. Verify PostgreSQL records and
native integrity, search documents/settings/keys, and application API behavior.
Keep the rehearsal isolated from production mounts and outbound network effects.

Apply only the rehearsed search migration. Remove its temporary `--upgrade-db`
command after the upgrade task succeeds. Recreate only these stack services and
verify original accounts, collections, links, archives and authentication values.
A healthy container alone is insufficient. Verify a second recreation uses only
the local cache. On missing/corrupt data, stop changed services, restore the
verified state and configuration with the prior compatible images, and prove
recovery. Keep backups if acceptance is inconclusive. After success, remove only
operation-created backup and restore copies.

## Search dependency upgrades

The private Meilisearch database in `lw_meili_151_data` requires an explicit
version migration. Follow the [Meilisearch upgrade procedure](../meilisearch/README.md#upgrades)
for this service and volume before recreating it with a new image. Verify isolated
restore and migration, then check index settings, document counts and Linkwarden
searches before accepting the update. Preserve PostgreSQL, bookmark/archive
volumes and API keys; a dependency-only update should recreate only the affected
search service after its data checks pass.

## Notes

- Apply changed environment values by recreating only the affected services with `up -d --no-deps --pull never`. A restart alone does not update container environment. Use the cache inputs and override below after adopting Infisical.
- **`NO_SECRET` / MissingSecretError:** NextAuth requires a non-empty `NEXTAUTH_SECRET`. Set it in `stack.env` (e.g. `openssl rand -base64 32`), then recreate only Linkwarden after verifying its original signing value. Do not generate a replacement key for an existing installation. Restore the verified cache if using Infisical.
- Optional: SMTP for email verification, S3/Spaces for storage, and many SSO providers, see [environment variables](https://docs.linkwarden.app/self-hosting/environment-variables) and the full [.env.sample](https://github.com/linkwarden/linkwarden/blob/main/.env.sample).

## Email / SMTP (optional)

For email verification and password recovery, use the shared **Postfix** relay. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) and [stacks/postfix/README.md](../postfix/README.md).

Add to `stack.env`:

| Variable | Value |
|----------|-------|
| `NEXT_PUBLIC_EMAIL_PROVIDER` | `true` |
| `EMAIL_FROM` | `noreply@yourdomain.com` |
| `EMAIL_SERVER` | `smtp://smtp-relay:587` (no auth; for STARTTLS on 587) |

Ensure your domain is in Postfix `ALLOWED_SENDER_DOMAINS`. **Internal-only (Mailpit):** If Postfix uses `RELAYHOST=mailpit:1025`, view caught emails at `https://mailpit.yourdomain.com`.
