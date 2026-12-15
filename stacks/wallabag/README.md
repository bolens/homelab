# Wallabag

Private read-it-later library using [Wallabag](https://doc.wallabag.org/) 2.6.14 with SQLite. Saves articles and supports per-user credentials for selected subscription sites. Credentials do not imply support for every publisher.

## Prepare and deploy

Run `./prepare-stack.sh`, configure settings and stage `SYMFONY__ENV__SECRET` plus a unique `BOOTSTRAP_ADMIN_PASSWORD` from Infisical into mode-0600 `stack.env.secrets`. Docker Compose 2.30 or newer is required for raw env delivery. Verify only the intended keys and exact read-back before atomic installation. Never print values or replace a working file with an empty failed export. Infisical retrieval is an explicit deployment operation, not a startup dependency.

Preparation copies only missing files, ensures `ingress-public`, refreshes the settings-only `.env` mirror and never starts containers. Set the exact HTTPS origin. Registration is disabled. No host port is published; Caddy reaches container port80. The entrypoint starts as root, initializes files and runs application workers as `nobody`. No privileged mode, Docker socket or host networking is used.

```sh
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env up -d
```

The first installer creates the upstream default `wallabag` account. Before enabling ingress, rotate its password through the native `fos:user:change-password` command, supplying the Infisical password through private stdin, and verify the old default is rejected. Do not run installer `--reset`. `BOOTSTRAP_ADMIN_PASSWORD` is an operator setup input, not an upstream automatic account override.

## Authentication and ingress

The pinned image has no native OIDC/SAML. Configure an Authentik single-application forward-auth provider for the exact HTTPS hostname, attach it to the embedded outpost and restrict it to the owner. The supplied Caddy example gates the whole site and removes client-supplied identity headers. Keep the default path-only forwarded URI. Wallabag's local login remains necessary after SSO.

Configure owner-only whole-site Cloudflare Access, DNS and optional tunnel routing to `http://caddy:80`. Do not expose the native OAuth/API endpoints outside the intended policy.

## Usage and checks

Sign in and save a controlled public article, reload the library and verify the saved record. `/api/info` provides internal application readiness. Check SSO independently and require anonymous edge requests, including API and token routes, to redirect or deny.

[Supported subscription sites](https://doc.wallabag.org/user/articles/restricted/) can use credentials entered through each user's application settings. Store any publisher credentials in Infisical before configuring them. No publisher account is provisioned automatically. Verify one supported publisher at a time and preserve unrelated account settings.

Wallabagger omits cookies on API calls, so it cannot send a browser's Cloudflare Access session. Whole-site Access blocks its API/token requests. The browser application remains usable. A separate private authenticated API route needs deliberate design and testing before claiming extension compatibility.

## Persistence and recovery

`wallabag_data` persists SQLite under `/var/www/wallabag/data`; `wallabag_images` persists downloaded images under `/var/www/wallabag/web/assets/images`. Preserve both volumes and the application secret. Before changes, record image/configuration and data baselines, quiesce the writer, back up all state and verify isolated restore files plus SQLite integrity. Recreate only Wallabag with the pinned image, then verify account access, saved articles and images. Restore the prior compatible image/configuration and verified state if data checks fail. Existing Restic scheduling can cover these volumes; verify actual snapshot inclusion. Remove only operation-created temporary copies after successful proof.

For host-level destination restrictions and persistent static endpoint ownership, follow [reader egress](../../documents/READER-EGRESS.md). Verify actual network denial after every deployment.
