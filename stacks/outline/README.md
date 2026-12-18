# Outline: team knowledge base and wiki

[Outline](https://www.getoutline.com/) is a collaborative knowledge base. This
stack runs Outline with Postgres, Redis, S3-compatible storage such as RustFS,
and Caddy. Authentication uses an external identity provider such as Keycloak
or Authentik.

**Website:** https://www.getoutline.com/  
**Docs:** https://www.getoutline.com/developers  
**Docker image:** https://hub.docker.com/r/outlinewiki/outline  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set at least:
     - `POSTGRES_PASSWORD` – DB password,
     - `URL` – public URL behind Caddy (e.g. `https://outline.yourdomain.com`),
     - `SECRET_KEY` and `UTILS_SECRET`,
     - `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` and bucket settings (if using RustFS or another S3 backend).
2. **Configure S3 (RustFS example)**
   - In `stack.env`, set:

     ```bash
     AWS_ACCESS_KEY_ID=OUTLINE_SERVICE_ACCOUNT_KEY
     AWS_SECRET_ACCESS_KEY=OUTLINE_SERVICE_ACCOUNT_SECRET
     AWS_REGION=us-east-1
     AWS_S3_UPLOAD_BUCKET_URL=https://s3.example.com
     AWS_S3_UPLOAD_BUCKET_NAME=outline
     ```

   - Browsers load attachments from `AWS_S3_UPLOAD_BUCKET_URL`, so use the public
     S3 origin, not an internal container address.
   - Create the `outline` bucket and a service account limited to it. See
     [stacks/rustfs/README.md](../rustfs/README.md#credentials) and
     [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
3. **Deploy**

   ```bash
   docker compose up -d
   ```

4. **Access**
   - Outline listens on port `3000` inside the container.
   - Put it behind Caddy on the `ingress-sensitive` network, e.g.:
     - `https://outline.yourdomain.com` → `outline:3000`

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `outline:3000`)                             |
| **Network** | `ingress-sensitive` for Caddy + `mail-clients` for SMTP + default internal network for DB/Redis |
| **Images**  | `outlinewiki/outline:1.13.0` and `redis:8.12.1-alpine` pinned by digest, `postgres:18-alpine` |
| **Storage** | `outline_pg18_data` (Postgres), `outline_data` (local app data/cache) |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `outline.yourdomain.com` → `outline:3000` |

## SSO / IdP integration

Outline is typically used with an external IdP (Google, OIDC, SAML, etc.). With this repo you can:

- Use **Keycloak** or **authentik** as the IdP.
- Configure an OIDC application in your IdP for Outline, pointing redirect URIs at `URL` (e.g. `https://outline.yourdomain.com/auth/oidc.callback`), and set the corresponding client ID/secret in additional env vars (see the Outline docs for the full list).

## Email / SMTP (optional)

For invites, document notifications, and magic-link sign-in, add SMTP env vars to `stack.env`. Use the shared **Postfix** relay:

| Variable | Value |
|----------|-------|
| `SMTP_HOST` | `smtp-relay` |
| `SMTP_PORT` | `587` |
| `SMTP_SECURE` | `false` (STARTTLS on 587) |
| `SMTP_USERNAME` | (leave empty) |
| `SMTP_PASSWORD` | (leave empty) |
| `SMTP_FROM_EMAIL` | `outline@yourdomain.com` |
| `SMTP_REPLY_EMAIL` | (optional) |

Ensure both Outline and Postfix are on `mail-clients`. For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`; all emails appear in the Mailpit web UI. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Notes

- This stack assumes an S3-compatible backend for file uploads; for RustFS, terminate TLS at Caddy.
- For advanced configuration (OIDC, more granular S3 settings), see the official Outline self-hosting docs.
