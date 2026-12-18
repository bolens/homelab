# HedgeDoc – collaborative markdown editor

[HedgeDoc](https://hedgedoc.org/) is a collaborative markdown editor for real-time note taking and documentation, similar to HackMD. This stack runs HedgeDoc with Postgres behind Caddy.

**Website:** https://hedgedoc.org/  
**Docs:** https://docs.hedgedoc.org/  
**Docker image:** https://quay.io/repository/hedgedoc/hedgedoc  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set:
     - `POSTGRES_PASSWORD` – DB password,
     - `CMD_DOMAIN` – public hostname (e.g. `hedgedoc.yourdomain.com`),
     - `CMD_SESSION_SECRET` – a persistent session signing value. Generate it only for a new deployment; preserve existing values during updates.
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - HedgeDoc listens on port `3000` inside the container.
   - Put it behind Caddy on the `ingress-public` network, e.g.:
     - `https://hedgedoc.yourdomain.com` → `hedgedoc:3000`

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `hedgedoc:3000`)                                |
| **Network** | `ingress-public` for Caddy, default stack network for Postgres, and the retained `mail-clients` attachment         |
| **Images**  | `quay.io/hedgedoc/hedgedoc:1.12.2` pinned by digest in Compose, `postgres:18-alpine`                     |
| **Storage** | `hedgedoc_pg18_data` (DB), `hedgedoc_uploads` (uploaded attachments)          |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `hedgedoc.yourdomain.com` → `hedgedoc:3000` |

## Authentication and email

HedgeDoc 1.x supports local email/password login. `CMD_EMAIL` enables that login method; it does not send email. This version has no native SMTP configuration, password-reset email or invitation-email flow. `CMD_SMTP_*` variables do not enable a sending feature. The existing `mail-clients` network attachment is retained for deployment compatibility and is not evidence of mail capability.

HedgeDoc supports Authentik through its generic OAuth2 integration. Its callback is `/auth/oauth2/callback`; configuration uses `CMD_OAUTH2_*`, including explicit authorization, token and user-info URLs. It does not perform OIDC discovery. Keep local login enabled until the existing user's identity and note ownership have a verified migration path. Version 1.12.2 separates users by authentication provider, so changing a local user's provider to OAuth2 disables that user's local-password login.

The stock 1.12.2 generic OAuth2 callback has two defects: an early circular model import can leave `models.User` unavailable, and its user-creation defaults omit the `profileid` column. Before enabling this flow, use a reviewed image that loads the models inside the callback and explicitly persists `profile.id.toString()` as `profileid`. Select that image through a local Compose override. Test first sign-in and repeat sign-in against the actual PostgreSQL ORM, then verify the original user's UUID, note ownership, revisions and attachments. A successful redirect alone does not establish correct account linking.

## Updates and secret delivery

Back up and verify the current PostgreSQL database, uploads and configuration before changing the image. Preserve users, note IDs and owners, revisions, uploaded files and the existing session signing value. An app-only update must leave the running database engine, database credentials and uploads volume unchanged. Retain the previous compatible image and verified full database recovery point because authentication migrations change the schema.

An optional local Infisical pilot can deliver only the existing `CMD_SESSION_SECRET` through a private cached raw env file in a deployment override. Verify the retrieved value byte-for-byte before adoption. Keep the bootstrap machine credential outside the app and Git, and retain the cache so app recreation does not depend on Infisical availability. Database credential delivery is a separate change: Compose currently interpolates `CMD_DB_URL` from the owning environment, so an appended container env file does not replace that interpolation.
