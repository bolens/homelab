# Keycloak – identity provider / SSO

[Keycloak](https://www.keycloak.org/) is an open-source identity and access management solution. It provides SSO, identity brokering, and user management, and can act as an OpenID Connect / OAuth 2.0 / SAML IdP for your other stacks (e.g. Outline, Grafana, Immich, Linkwarden).

**Website:** https://www.keycloak.org/  
**Docs:** https://www.keycloak.org/documentation  
**Container docs:** https://www.keycloak.org/server/containers  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set:
     - `POSTGRES_PASSWORD` – strong DB password,
     - `KEYCLOAK_ADMIN_PASSWORD` – admin console password,
     - `KC_HOSTNAME` – public URL behind Caddy (e.g. `https://keycloak.yourdomain.com`).
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Keycloak listens on port `8080` inside the container.
   - Put it behind Caddy on the `ingress-sensitive` network, e.g.:
     - `https://keycloak.yourdomain.com` → `keycloak:8080`
   - Then open the URL and log in with `KEYCLOAK_ADMIN` / `KEYCLOAK_ADMIN_PASSWORD`.

## Configuration

| Item        | Details                                                                        |
| ----------- | ------------------------------------------------------------------------------ |
| **Access**  | Via Caddy (reverse-proxy to `keycloak:8080`)                                  |
| **Network** | `ingress-sensitive` for Caddy + `mail-clients` for SMTP + default internal network for DB |
| **Images**  | Keycloak and PostgreSQL 18, using the pins in `docker-compose.yml`                      |
| **Storage** | `keycloak_pg18_data` volume for Postgres data                                   |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `keycloak.yourdomain.com` → `keycloak:8080` |

## Integrations

- Use Keycloak as an OIDC / OAuth 2.0 IdP for:
  - Stacks that support OIDC natively (e.g. Outline, Grafana, Immich, Linkwarden, LibreChat, etc.).
  - Cloudflare Access (Zero Trust) if you want Keycloak to back Access as an IdP.
- Typical pattern:
  - Create a **realm** for your homelab.
  - Create **clients** for each app (set redirect URIs to the app's Caddy URL).
  - Configure each app with the corresponding client ID/secret and discovery URL.

## Email / SMTP (optional)

For password reset and verification emails, configure mail in **Realm** → **Realm settings** → **Email**:

- **Host:** `smtp-relay` (ensure Keycloak is on `mail-clients`)
- **Port:** `587`
- **From:** `keycloak@yourdomain.com` (must match Postfix `ALLOWED_SENDER_DOMAINS`)
- **Enable StartTLS:** yes (or no for internal-only Mailpit)
- **Authentication:** off for the shared relay (no homelab-user/password)

For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`. All emails appear in the Mailpit web UI. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Notes

- This stack uses PostgreSQL 18 with `PGDATA=/var/lib/postgresql/data`. Changing a PostgreSQL major version requires a separate verified data migration.
- When changing `KC_HOSTNAME` or TLS settings, restart the stack to ensure Keycloak picks up the new configuration.

## Infisical secret delivery

Use a dedicated Infisical project with production values in `prod:/` for database and bootstrap credentials, configured client secrets and realm signing keys. Keep password verifiers and the complete realm database in the native database.

Follow [secret delivery and recovery](../../documents/INFISICAL-DELIVERY.md) when adopting the
running deployment. Keep committed examples as placeholders. Preparation keeps
existing runtime configuration and does not fetch secrets or start containers.

Initialization and bootstrap settings apply to first setup. They do not prove
the current account password or token works. Verify native authentication before
marking a credential active. Preserve current accounts during migration.

## Upgrades

Review the [Keycloak upgrading guide](https://www.keycloak.org/docs/latest/upgrading/index.html)
before changing the pinned release. Rehearse against an isolated PostgreSQL
restore and test existing OIDC/SAML clients and administrative automation.
Keycloak 26.8.3 requires the `kc-admin-api` scope and matching audience for the
Admin REST API. Assign that scope to custom administrative clients instead of
disabling the audience check. Preserve issuer URLs and signing identities.
Rollback requires the matching verified database dump and prior compatible
application image.
