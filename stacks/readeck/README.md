# Readeck

Private article library using the pinned [Readeck](https://readeck.org/en/docs/) 0.23.6 image. Saves article text, images, labels and reading progress. This stack uses native Authentik OIDC and expects whole-site owner-restricted edge access.

## Preparation

Docker Compose 2.30 or newer is required for raw env files. Run `./prepare-stack.sh`, configure `stack.env`, and stage secrets from Infisical into mode-0600 `stack.env.secrets`. Preparation preserves existing files, refreshes the settings-only `.env` mirror, ensures `ingress-public`, and never starts containers.

Create the Compose-managed `readeck_data` volume and initialize its ownership for UID/GID1000 before first startup. Verify its Docker mount identity before changing ownership. Do not recursively change ownership of unrelated host storage. The volume uses `nocopy` so image initialization cannot replace the prepared ownership. The application runs as UID1000 with no Linux capabilities and publishes no host port. It listens on8000 and persists SQLite, configuration and saved articles under `/readeck`.

## Secrets and identity

Store `READECK_SECRET_KEY`, `READECK_AUTH_OIDC_PROVIDERS_0_CLIENT_SECRET` and a unique `BOOTSTRAP_PASSWORD` in a dedicated Infisical project/environment. Export only these keys to a private candidate, verify exact read-back without printing values, and atomically stage the raw env file. Preserve the secret key with backups. Fetching is an explicit deployment step, so an Infisical outage does not overwrite working runtime settings.

Create an Authentik confidential OAuth2/OIDC provider. Register the exact callback `https://readeck.example.com/login/oidc`, select openid/email/profile/groups scope mappings and restrict the application to the intended owner. Set the issuer and client ID in settings. Map the intended owner group to `admin`. The example disables new-account provisioning, requiring an existing matching account.

Bootstrap the owner through the native CLI with its password read from the environment:

```sh
docker compose exec readeck /bin/readeck user -config config.toml \
  -user owner -email owner@example.com -group admin -password env:BOOTSTRAP_PASSWORD
```

Verify OIDC links this account and preserves its admin group. Native OIDC protects application sessions and API tokens. Configure the entire hostname under owner-only Cloudflare Access before exposing Caddy ingress. The Caddy example preserves external HTTPS scheme/host and drops untrusted identity headers. It requires no forward-auth bypass for the native callback.

## Deployment and verification

```sh
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env up -d
```

The native healthcheck tests TCP readiness. Also sign in, save a controlled public article, reload it and check its library record. Anonymous public browser/API requests must be denied or redirected by the edge policy. Review egress restrictions: arbitrary article URLs must not grant access to private networks. A shared bridge alone does not establish isolation.

## Browser extension limitation

The official extension deliberately sends API requests with `credentials: "omit"`. It cannot use Cloudflare Access session cookies and has no native service-token header support. Whole-site Access therefore blocks its background API calls. Browser sign-in alone does not fix this. Use the browser application until a separately reviewed private authenticated API route is available. Do not disable whole-site protection to make a test pass.

## Backup and recovery

Back up the complete volume, settings, secrets and ingress. Quiesce this application or use its documented consistent database method. Restore to isolated storage, compare files and verify SQLite integrity before any update. Pin the intended image, preserve state, verify login and saved articles after recreation, and restore the prior image/configuration plus verified data if preservation fails. Existing Restic scheduling can include the volume; confirm actual snapshot inclusion. Keep normal retained backups and remove only operation-created temporary copies after successful verification.

For host-level destination restrictions and persistent static endpoint ownership, follow [reader egress](../../documents/READER-EGRESS.md). Verify actual network denial after every deployment.
