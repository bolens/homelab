# Linkding – lightweight bookmark manager

[Linkding](https://linkding.link/) is a simple, self-hosted bookmark manager with tags, full-text search, and import (Netscape bookmarks, etc.). This stack runs Linkding behind Caddy. No host ports; access via Caddy.

**Website:** https://linkding.link/  
**Docs:** https://linkding.link/installation  
**GitHub:** https://github.com/sissbruecker/linkding  
**Docker image:** https://hub.docker.com/r/sissbruecker/linkding  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Optionally set `TZ`.
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Linkding listens on port `9090` inside the container.
   - Put it behind Caddy on the `ingress-public` network, e.g.:
     - `https://linkding.yourdomain.com` → `linkding:9090`
   - Create the administrator with `LD_SUPERUSER_NAME` and `LD_SUPERUSER_PASSWORD`, or the documented `manage.py createsuperuser` command. Public registration is disabled.

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `linkding:9090`)                                 |
| **Network** | `ingress-public` (dedicated Caddy-to-service ingress)                        |
| **Images**  | `sissbruecker/linkding:1.47.0`                                              |
| **Storage** | `linkding_data` (SQLite and uploads)                                        |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `linkding.yourdomain.com` → `linkding:9090` |

For optional env (e.g. `LD_HOST`, `LD_SERVER_PORT`, authentication), see [Linkding options](https://linkding.link/options/).

## Arcane

Create an Arcane project from this directory; ensure `stack.env` exists. No host ports; use Caddy to expose the service.

## Secrets and updates

For an administrator bootstrap account, supply `LD_SUPERUSER_NAME` and the existing `LD_SUPERUSER_PASSWORD` through the deployment environment. Keep credentials outside Git. If an external secrets manager supplies the password, stage a private local cache explicitly before deployment and preserve its value during image changes. Preparation does not fetch or rotate credentials.

The image is pinned to Linkding 1.47.0 with an immutable digest. Before updating, stop the writer and back up the complete `linkding_data` volume, settings and matching credentials. Restore to isolated storage, compare file content and metadata, and verify SQLite integrity and existing users, bookmarks, tags and archives. Rehearse the candidate in isolation, then verify application readiness and original records after recreation. If preservation fails, restore the verified volume and prior compatible image. Remove only temporary copies created for the verified operation.

## Native Authentik SSO and private secret delivery

Create an owner-restricted confidential authorization-code client with strict
callback `https://linkding.example.com/oidc/callback/`, RS256, PKCE and only
`openid email profile`. Configure the endpoints and client ID shown in
`stack.env.example`. Keep `LD_DISABLE_LOGIN_FORM=false` and certificate
verification enabled. The native backend matches existing users by email,
case-insensitively. Confirm one matching owner before the first SSO login, and
keep the IdP owner-only rather than opening enrollment. Existing local username,
password, privileges and API tokens must remain intact.

Before deployment, back up the complete volume and effective configuration and
verify an isolated SQLite restore. Compare the original owner ID, password hash,
bookmarks, tags, archives, tokens and files after migration. Verify a real SSO
callback and reload as the original owner, without a duplicate account. A
visible SSO button alone is insufficient. If a saved password fails, inspect the
existing account and configured credential before considering any reset.

Store the unchanged existing `LD_SUPERUSER_PASSWORD` and new
`OIDC_RP_CLIENT_SECRET` in Linkding's dedicated Infisical project. Use a project-only
Viewer identity and an owner-only bootstrap file outside Git and the container.
With an existing private parent directory, stage a separate candidate:

```sh
python3 ../infisical/stage-app-secrets.py --app linkding \
  --credentials /private/linkding/reader.json --output /private/linkding/candidate
```

Reader fields are `url`, `project_id`, `environment`, `secret_path`, `client_id`
and `client_secret`. Verify the original password is unchanged. Install the
candidate privately, set `LINKDING_SECRETS_DIR`, and include
`docker-compose.infisical.yml` with the existing owning Compose files. Raw env
files require Compose 2.30 or later. Remove any higher-priority obsolete secret
assignment only after comparing the complete effective model privately. Use the
same files for future recreation. Cached startup does not contact Infisical.
Preparation does not stage credentials or start containers. Refreshes create a
new candidate and leave the active cache unchanged.

Linkding 1.47.0 has no native SMTP configuration or email-delivery workflow in
this stack. Its login recovery uses the documented Django administrator command,
not an email reset. Authentik's separate SMTP verification does not establish an
app-level Linkding sender.
