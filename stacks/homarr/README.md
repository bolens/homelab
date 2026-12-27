# Homarr – homelab dashboard

[Homarr](https://homarr.dev/) is a dashboard for your homelab: add links to your services, widgets (Docker, Uptime Kuma, etc.), and optional integrations. This stack runs Homarr behind Caddy. No host ports; access via Caddy.

**Website:** https://homarr.dev/  
**Docs:** https://homarr.dev/docs/  
**GitHub:** https://github.com/homarr-labs/homarr<br>
**Docker image:** https://github.com/homarr-labs/homarr/pkgs/container/homarr<br>

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Generate `SECRET_ENCRYPTION_KEY` with `openssl rand -hex 32` and save it in `stack.env`. Preserve this key with the application backup.
   - Optionally set `TZ`.
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Homarr listens on port `7575` inside the container.
   - Put it behind Caddy on the `ingress-admin` network, e.g.:
     - `https://homarr.yourdomain.com` → `homarr:7575`
   - Add your apps and widgets in the UI (drag-and-drop).

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `homarr:7575`)                                   |
| **Networks** | `ingress-admin` for Caddy, `media-automation` and `media-services` for dashboard integrations, plus private `docker-api` |
| **Images**  | Immutable Homarr image in `docker-compose.yml`                                               |
| **Storage** | `homarr_appdata`; Docker integration uses a scoped private proxy |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `homarr.yourdomain.com` → `homarr:7575` |

## Arcane

Create an Arcane project from this directory; ensure `stack.env` exists. No host ports; use Caddy to expose the service.

The Docker widget connects to `homarr-docker-socket-proxy`. Container
start/stop/restart operations remain enabled, while container creation,
deletion, exec, volume, secret, and host-management APIs remain blocked.

## Updates

Container liveness uses the image's native Node `HEAD /api/health/live` check.
The 2.x image does not include `wget`; carrying a 1.x `wget` check forward makes
Docker report an otherwise responsive app as unhealthy.

Before replacing the image, record its current identity and stop only Homarr for
an application-consistent backup of `homarr_appdata` and runtime configuration,
including `SECRET_ENCRYPTION_KEY`. Verify an isolated restore with the original
image, then test the selected image on a separate restored copy. Keep the original
backup and image until login, dashboard data and integrations pass verification.
If the new image fails, restore the verified data/configuration with the prior
image rather than reusing a potentially migrated database. Review the selected
[release notes](https://github.com/homarr-labs/homarr/releases) before deployment.

A 1.x to 2.x upgrade changes layouts, sections and widget options. Preserve the
complete volume, including embedded SQLite and Redis state. Compare users,
passwords, groups, board ownership, widgets and integration decryption after
rehearsal. Rollback requires the compatible full appdata backup and original
image. The socket proxy is a separate service. If its bind mount retains an old
Docker socket inode after daemon replacement, recreate the proxy with the same
configuration and verify both its health and API restrictions.

## Existing accounts and OIDC

Native OIDC uses the exact callback `/api/auth/callback/oidc`. The optional
configuration is shown in `stack.env.example`. Keep credentials enabled, use
`openid email profile` scopes, disable auto-login and both dangerous account-linking
flags, and set `AUTH_OIDC_GROUPS_LOCAL_MANAGEMENT=true` to preserve local
permissions. Link the provider through the native sign-in action while logged in
as the existing local owner on the same canonical origin. Verify the same user
UUID, local password, groups and boards afterward. Email equality alone does not
prove account ownership.

To link with the native login form, open two login tabs first. Sign in with the
original local account in the first tab. Then use **Login with Authentik** in the
second tab, which shares that authenticated session. Verify the original user UUID
and dashboard, then sign out and test Authentik login and reload independently.
An OAuth login started without the original session can create a separate user;
matching email addresses do not merge existing accounts.

Homarr has no native SMTP or recovery-email sending feature in this version.
Administrative password recovery is separate from email delivery.

## Optional Infisical delivery

Deliver the existing `SECRET_ENCRYPTION_KEY` through a private cached raw env-file
override with Compose 2.30 or later. Compare its bytes with the current effective
value before removing only that assignment from the owning environment. Keep the
bootstrap credential outside the app and Git. App recreation uses the cache and
does not require a live Infisical fetch. Deliver an OIDC client secret separately
only after approving its provider and callback. Preserve every other effective
setting and keep the encryption key unchanged during this migration.
