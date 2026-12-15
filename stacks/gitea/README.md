# Gitea – self-hosted Git service

[Gitea](https://about.gitea.com/) is a lightweight, self-hosted Git service with a web UI, issue tracking, and basic CI integrations.

**Website:** https://about.gitea.com/  
**Docs:** https://docs.gitea.com/  
**Docker image:** https://hub.docker.com/r/gitea/gitea  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set:
     - `GITEA_DB_PASSWORD` – DB password,
     - `GITEA_ROOT_URL` – public URL behind Caddy (e.g. `https://gitea.yourdomain.com`),
     - optionally `USER_UID` / `USER_GID` to match your host user.
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Gitea listens on port `3000` inside the container.
   - Put it behind Caddy on the `ingress-admin` network, e.g.:
     - `https://gitea.yourdomain.com` → `gitea:3000`
   - Complete the initial web-based setup, pointing the database to `postgres:5432` with the credentials above.

## Deploying via Portainer

1. **Stacks** → **Add stack** → paste the contents of `docker-compose.yml`.
2. **Environment variables** (required):
   - `GITEA_DB_PASSWORD` – Postgres password (e.g. `openssl rand -base64 24`)
   - `GITEA_ROOT_URL` – public URL behind Caddy, e.g. `https://gitea.yourdomain.com`
   - `GITEA_DB_NAME`, `GITEA_DB_USER` (optional; default `gitea`)
   - `USER_UID`, `USER_GID` (optional; default 1000)
3. Ensure the **ingress-admin** and **mail-clients** networks exist.
4. Deploy. On first access, complete the web setup wizard; the database is pre-configured via env vars.

## Create initial admin user (CLI)

If you prefer to create the first admin user via CLI instead of the web wizard:

```bash
docker exec -it gitea gitea admin user create \
  --username homelab-admin \
  --password YOUR_SECURE_PASSWORD \
  --email your@email.com \
  --admin
```

Generate a password with `openssl rand -base64 24`. Use `--random-password` to have Gitea generate one (check container logs for the value).

## Configuration

| Item        | Details                                                                  |
| ----------- | ------------------------------------------------------------------------ |
| **Access**  | Via Caddy (reverse-proxy to `gitea:3000`)                                |
| **Network** | `ingress-admin` for Caddy + `mail-clients` for SMTP + default internal network for Postgres |
| **Images**  | `gitea/gitea:28.4.0`, `postgres:18.6-alpine`                               |
| **Storage** | `gitea_pg18_data` (Postgres), `gitea_data` (`/data` – repos, configs, etc.) |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `gitea.yourdomain.com` → `gitea:3000` |


## Email / SMTP (optional)

For notifications (password reset, issue mentions, etc.), configure mail in **Site administration** → **Configuration** → **Mailer**. Use the shared Postfix relay:

- **SMTP Host:** `smtp-relay` (container name on `mail-clients`)
- **SMTP Port:** `587`
- **SMTP User / Password:** leave empty for the relay (no auth)
- **From email:** e.g. `gitea@yourdomain.com`

Ensure your domain is in Postfix `ALLOWED_SENDER_DOMAINS`. For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`; view caught emails at `https://mailpit.yourdomain.com`. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

Gitea can act as the Git provider for the `woodpecker-ci` stack via OAuth; see that stack's README for integration notes.

## Optional Gotify activity notifications

Use the [Gotify event adapter](../gotify/README.md#gitea-and-woodpecker) with one
signed system webhook for PR, release and commit-status events. It separates
repository activity from Woodpecker failures and deduplicates repeated deliveries.
Keep existing repository hooks and OAuth applications. Allow only the adapter's
exact private VPN destination in the outbound webhook policy when needed.


## Optional Infisical delivery

Store the existing `GITEA_DB_PASSWORD` and `GITEA_METRICS_TOKEN` in a dedicated
Infisical project at `prod:/`. Import the original values without rotating them.
Keep generated signing, encryption and SSH keys in `/data` with its backups.

Stage a new cache into an owner-only directory. The helper fetches exactly the
two expected keys, creates a new mode-0600 file, and refuses overwriting files.
It quotes Compose interpolation values to preserve dollar signs and punctuation.

```sh
mkdir -m 700 secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --profile OPERATOR_PROFILE --output secrets/infisical.env.new
```

Verify the staged values against the existing runtime privately. Move the
verified candidate to `infisical.env`, then remove migrated assignments from
`stack.env` and any `.env` mirror. Include `docker-compose.infisical.yml` in
**every** subsequent deployment, with cache interpolation selected first:

```sh
docker compose --env-file infisical.env --env-file stack.env \
  -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
```

Use the same arguments for authorized lifecycle commands. Existing deployment
owners must preserve their additional overrides. Local cache delivery supports
restarts without Infisical and gives containers no Infisical operator token.
Keep credentials and cache files outside Git. For Portainer, supply the same
values securely through its environment inputs and preserve existing settings.

## Updates and recovery

Quiesce Gitea before backing up `/data`, its complete PostgreSQL state and the
matching deployment configuration. Preserve repositories, LFS objects,
attachments, packages, application encryption keys, SSH keys, webhooks and OAuth
applications together. Restore the backup in an isolated network, verify every
file hash and permission, check Git object integrity, and compare database
records before starting a candidate image against a separate working copy.

Gitea 28 drops the historical `1.` version prefix. Review its outbound-request
policy migration before updating from 1.27. The old `external` host preset is
removed. Preserve each intended webhook and mirror destination with the new
`security` and `migrations` egress settings. Set `actions.RUN_RETENTION_DAYS=0`
before upgrading if retaining all existing Actions runs is required. Explicitly
preserve the site's registration policy and `server.ROOT_URL`.

After the update, check repository refs and files, database integrity, accounts,
OAuth clients, webhooks, metrics authentication and CI connectivity. A healthy
container does not prove preservation. A rollback across schema versions needs
the verified pre-update database and `/data` together with the prior image.
Do not attach the prior image to a database migrated by the newer release.
