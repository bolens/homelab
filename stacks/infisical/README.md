# Infisical

Self-hosted secrets manager for API keys, environment variables, and config. Sync secrets to apps, CI/CD, and CLI. Open-source alternative to Doppler, Vault (simpler), and env vaults.

**Website:** https://infisical.com  
**Docs:** https://infisical.com/docs/documentation/getting-started/overview  
**GitHub:** https://github.com/Infisical/infisical  
**Docker image:** https://hub.docker.com/r/infisical/infisical  
**Releases:** https://github.com/Infisical/infisical/releases

## Quick start

For a new deployment:

1. Run `./prepare-stack.sh`. It copies missing examples, ensures external networks,
   and refreshes the generated `.env` mirror from `stack.env`. It starts no containers.
2. Edit `stack.env`. Generate unique keys once with the commands below and set
   `SITE_URL` to the exact HTTPS origin configured in Caddy.
3. Edit the generated `caddy_snippet.conf` and configure private DNS and client trust
   for Caddy's local CA. The env example uses `https://infisical.home`. Prefer a private
   `infisical.home.arpa` DNS name and update `SITE_URL` to match when using it.
4. Validate and deploy explicitly:

   ```bash
   docker compose --env-file stack.env config --quiet
   docker compose --env-file stack.env up -d
   docker compose --env-file stack.env ps
   ```

5. Open the configured URL and create the first account. Disable open signup in
   instance settings after onboarding. Keep account recovery material outside Infisical.

For an existing deployment, preserve its keys, credentials, images and volumes.
Follow [backup and recovery](#backup-and-recovery) before recreating services.
Preparation never replaces existing `stack.env` or Caddy content. Its `.env` mirror
is generated and replaced, so do not maintain it independently. Explicit
`--env-file stack.env` avoids depending on that mirror's freshness.

## Configuration

| Contract | Behavior |
| --- | --- |
| Application | Digest-pinned Infisical image in `docker-compose.yml`; Node production mode |
| Database | PostgreSQL 18; existing `infisical_pg18_data` mounted at `/var/lib/postgresql/data`, with explicit `PGDATA` |
| Cache/queue | Redis on dedicated `infisical` bridge; no published port |
| Access | Caddy on `ingress-sensitive`, upstream `infisical:8080`; no host port |
| SMTP | Optional shared relay on `mail-clients`; configure its actual port and TLS trust |
| Health | `/api/status`, checked inside the application container |
| Environment | App reads `stack.env`; PostgreSQL receives only its database variables |

`stack.env` is both the application env file and the explicit Compose interpolation
input. `--env-file` alone does not inject variables into containers. Shell exports
can override interpolation values, so use a clean deployment environment. PostgreSQL
receives its username, database and password through `environment:`. Optional app
settings, including SMTP and OAuth, pass through the app's `env_file`.

**Portainer:** This definition requires the referenced `stack.env` file at the
Compose deployment location. Entering variables in Portainer's Environment panel
alone does not provide that file. Use a checkout-based deployment with the local
file or a separately reviewed Portainer definition. Do not paste private values
into committed examples.

## Environment variables

`stack.env.example` owns the supported example keys. Required values are checked
for presence during Compose interpolation, but example placeholders are not valid
production credentials.

| Variable | Purpose |
| --- | --- |
| `ENCRYPTION_KEY` | Legacy format: 32 hex characters generated from 16 random bytes; preserve the exact string |
| `AUTH_SECRET` | JWT signing secret; preserve during maintenance |
| `POSTGRES_PASSWORD` | Existing database password; must match the URI |
| `POSTGRES_USER`, `POSTGRES_DB` | Defaults: `infisical` |
| `DB_CONNECTION_URI` | Expanded from the database values in the env file; URL-encode reserved characters in existing credentials |
| `REDIS_URL` | Default `redis://redis:6379` |
| `SITE_URL` | Exact HTTPS origin used by the operator and recovery email links |

For new deployments only, generate and save each value once using a private editor
or password manager. Do not append duplicate assignments or regenerate existing keys.

```bash
openssl rand -hex 16     # ENCRYPTION_KEY
openssl rand -base64 32  # AUTH_SECRET
openssl rand -hex 24     # POSTGRES_PASSWORD: URI-safe characters
```

Set optional `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_ADDRESS`, `SMTP_FROM_NAME`, and
provider authentication where needed. Check the [relay contract](../postfix/README.md)
and its actual listener. If the relay targets Mailpit, messages stay in
[Mailpit](../mailpit/README.md) and do not reach an external inbox. A configured
SMTP flag proves only that settings exist. Verify TLS trust and actual delivery.
A self-signed relay needs a trusted certificate chain in the application. Do not
use a global TLS verification bypass. See upstream's [environment reference](https://infisical.com/docs/self-hosting/configuration/envars).

## Internal SMTP certificate trust

If the internal relay presents a self-signed certificate, opt in to
`docker-compose.smtp-ca.yml` after verifying its identity through the owning
relay configuration. Supply these interpolation inputs in a private file:

- `SMTP_CERT_HOST`: the DNS name on the relay certificate.
- `SMTP_RELAY_ADDRESS`: the current relay address reachable on `mail-clients`.
- `SMTP_CA_CERT_PATH`: an absolute path to the verified PEM certificate or CA bundle.

The override mounts that file read-only and sets Node's
[`NODE_EXTRA_CA_CERTS`](https://nodejs.org/api/cli.html#node_extra_ca_certsfile).
It maps a non-loopback certificate hostname to the relay inside the Infisical container,
so both trust and hostname validation remain enabled. It does not change public
DNS, the shared relay, or other applications. A changed relay address or renewed
certificate requires a reviewed update. Missing bind sources fail instead of
creating directories. Preserve any existing additional Node CA bundle when
adopting this override.

```bash
docker compose --env-file stack.env --env-file /private/smtp-trust.env \
  -f docker-compose.yml -f docker-compose.smtp-ca.yml config --quiet
# After the backup/restore and change checks below, use the same files for up.
```

Do not use `localhost` or a loopback-only certificate name for a relay in another
container. Nodemailer treats localhost specially and may connect to Infisical's
own loopback address despite a hosts-file mapping. Use a correctly named relay
certificate, or authenticated SMTP directly to the provider with normal TLS
verification. Port 465 uses implicit TLS; preserve the provider's required
username, sender authorization and credential scope.

This override does not repair credentials or an upstream provider rejection.
A recovery request must still be verified through relay acceptance and inbox
receipt. `SMTP_HOST` from the override takes precedence over the app env file.

## Backup and recovery

A database dump without the original `ENCRYPTION_KEY` cannot recover stored secrets.
Keep recovery material outside Infisical and outside Git with owner-only access.
Before any live change:

1. Record the actual image IDs, Compose project/configuration, mounts, environment
   and baseline counts for accounts, projects and secrets in a private bundle.
2. Quiesce affected application writers. Back up `stack.env`, its `.env` mirror,
   live Compose/ingress configuration, PostgreSQL and Redis state. Use a consistent
   database dump or stopped-volume copy. Preserve existing backup policies.
3. Restore into isolated storage using the original compatible PostgreSQL image.
   Verify file integrity, database readability, row counts and key availability.
   Do not attach the recovered database to the live app or send recovery emails.
4. Apply the scoped change, then verify `/api/status`, browser login, the original
   accounts/projects and retrieval of a known secret. Container health alone is
   insufficient. Confirm environment and data preservation privately.
5. If data checks fail, stop the changed app and restore the verified original
   configuration/state with its compatible images. Verify recovery before resuming.
6. After successful verification, remove only temporary backup/restore copies made
   for this operation. Retain them if verification is inconclusive.

Do not replace the encryption key, downgrade database files, rename the existing
volume, or use `docker compose down -v` to repair access. Image upgrades require a
separate compatibility review. Redis/PostgreSQL tags remain as supplied by the
existing stack; this repair does not upgrade them.

## One-app pilot

Follow [PILOT.md](PILOT.md) to adopt only ConvertX's existing `JWT_SECRET` using a
read-only identity and a local file. The app keeps its last deployed value when
Infisical is unavailable. No fleet-wide integration is enabled by this stack.

## Private SSO image and identity providers

The default image remains the upstream digest. An operator can explicitly select
an accepted private Harbor digest using `INFISICAL_IMAGE` in the Compose
interpolation environment. The separately maintained private build recipe verifies exact upstream source
and narrowly enables the OIDC capability when
`HOMELAB_OIDC_SSO=true`. It preserves the upstream license notices and does not
claim different licensing rights. Its source and image are maintained privately, outside this public repository
and the public GHCR pipeline.

The private image offers an explicit `HOMELAB_PREMIUM_FEATURES=true` setting
for its reviewed self-hosted capabilities, including audit logs. Audit capture
uses `HOMELAB_AUDIT_LOG_RETENTION_DAYS`, defaulting to 30 days; existing generation
and event-selection policy remain authoritative. The narrower
`HOMELAB_OIDC_SSO=true` setting remains available for an OIDC-only deployment.
Both flags default off and have no effect on the upstream image.

Capabilities expose configuration; they do not create external integrations,
change membership or enable enforcement automatically. Keep SSO enforcement and
group management off during initial adoption. The standard image does not enable
FIPS mode or provide managed-service/support entitlements. Hardware-dependent
features need their actual external prerequisites. Preserve license verification,
billing/expiry metadata, existing access policies and operational rate limits.
A successful build does not prove configured features work.

Use the normal organization DNS challenge for email-domain verification. Audit
acceptance requires a known authenticated action to reach persistent storage and
be retrievable with the intended scope. Test the existing project's Viewer access
and unrelated-project/organization denial; do not grant broader permissions just
to produce a test result.

Infisical supports one organization OIDC configuration. Use a broker such as
Authentik for multiple upstream identities. Google and GitHub also have native
OAuth login paths using the commented example environment variables, without
a private image. Their callback URLs are respectively `SITE_URL/api/v1/sso/google`
and `SITE_URL/api/v1/sso/github`. Register exact HTTPS callbacks. Cloudflare Access
protection alone is not an Infisical identity provider; federation requires an
actual supported issuer or broker configuration.

For tunnel access, opt in to the commented HTTP ingress example, configure its
matching tunnel hostname, and use that HTTPS public origin as `SITE_URL`. An
optional alternate hostname redirects to the canonical hostname, preserving the
path and query. Keep LAN API access available for clients that already use it;
update their trusted origin deliberately before adding redirects. A blank page
with HTTP 200 can mean Caddy has no matching site block: verify the actual app's
`/api/status` JSON and static assets, not the status code alone.

If login succeeds but a reload returns to login, inspect the session refresh
request at `/api/v1/auth/token`. An empty POST forwarded with chunked encoding
can fail with `FST_ERR_CTP_INVALID_MEDIA_TYPE` before cookie validation. For a
Cloudflare Tunnel, a path-specific ingress rule with
[`originRequest.disableChunkedEncoding: true`](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/origin-parameters/)
can preserve the empty request framing. Keep other routes unchanged, verify that
an existing session survives reload, and confirm missing credentials are still
rejected. Do not disable cookie or token validation to repair this symptom.

Before replacing a live image or canonical origin, follow the verified backup
procedure above. In isolated tests and after deployment, verify owner login,
OIDC success and refusal, recovery email receipt with the correct link origin,
and the existing machine identity's secret read/write restrictions. Preserve
the old compatible image until those gates pass.

## Upgrading from 0.165.x

The default image is pinned by digest in `docker-compose.yml`; `INFISICAL_IMAGE`
can select a reviewed private build instead. Deployments still on 0.165.x
must back up and verify a database restore before applying it. Review the
[upgrade guide](https://infisical.com/docs/self-hosting/guides/upgrading-infisical)
and [release notes](https://github.com/Infisical/infisical/releases/tag/v0.167.6).
Startup applies schema migrations, including removals and backfills for other
features. Identify the actual pending migration ledger and confirm affected data
before running them; a tag change is not a preservation check.

Rehearse on an isolated restored database with external effects blocked. Preserve
all existing projects, roles/memberships, machine-auth settings, encrypted secret
values and version history. Compare reviewed stable fields or old-column
projections after schema changes, then retrieve a known existing secret through
its original read-only identity and verify write denial. Rebuild private custom
images against the target's exact source/runtime and native build toolchain.

Rollback restores the compatible pre-upgrade database, Redis/configuration and
image together. Never point the previous application image at the newer schema.
After upgrade, verify owner login, canonical HTTPS/static assets, app-native
recovery email receipt and existing secret consumers before enabling new SSO or
migrating more apps. Current image acceptance is separate from source validation.
