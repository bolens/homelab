# OpenGist

OpenGist is a self-hosted Gist service backed by Git, providing paste/snippet sharing with syntax highlighting.

**Website:** https://opengist.io

**GitHub:** https://github.com/thomiceli/opengist

**Image:** `ghcr.io/thomiceli/opengist:1.15.3`, digest-pinned in Compose

## Setup

1. Run `./prepare-stack.sh` to copy missing environment and Caddy examples and
   ensure the external `ingress-public` network. Preparation starts no containers.
2. Edit `stack.env`. Set `PUID` and `PGID` to the intended owner and choose
   `OPENGIST_SSH_PORT`, default `2222`. Set `OG_EXTERNAL_URL` to the canonical
   public origin, for example `https://gist.example.com`.
3. Configure the local Caddy snippet. HTTP traffic goes to `opengist:6157` on
   `ingress-public`; the host publishes only Git-over-SSH. The ingress example
   serves `gist.example.com` and redirects `opengist.example.com` there with HTTP
   308, preserving paths and query strings. Configure DNS and tunnel routes for
   both public names while retaining the existing access policy.
4. Validate, pull the reviewed image and deploy explicitly:

   ```sh
   docker compose --env-file stack.env config --quiet
   docker compose --env-file stack.env pull opengist
   docker compose --env-file stack.env up -d
   ```

For an existing installation, follow the backup and upgrade procedure below first.

## Configuration and storage

| Item | Contract |
| --- | --- |
| Ownership | `PUID` and `PGID` map to the image's `UID` and `GID`, default `1000` |
| Shared environment | Optional `../../shared.env` supplies TZ and locale |
| Persistent data | Named volume `opengist_data` mounted at `/opengist` |
| Protected state | SQLite database, Git repositories, search index, sessions, SSH keys and `opengist-secret.key` |
| HTTP | Container port `6157`, reached through Caddy |
| SSH | Host TCP `OPENGIST_SSH_PORT`, default `2222`, to container port `2222` |
| Health | `/healthcheck` inside the application container |

`OPENGIST_CONFIG_DIR` and `OPENGIST_CONFIG_DIR_ON_HOST` are not consumed by this
Compose definition. No configuration bind mount is created. Configure optional
OAuth providers through supported `OG_*` variables in `stack.env`, or explicitly
mount a YAML file as described in the [upstream configuration guide](https://opengist.io/docs/configuration/configure.html).
Keep provider secrets private. The default example contains no env secrets.

## Infisical binary key delivery

OpenGist normally generates a 32-byte binary key at
`/opengist/opengist-secret.key`. It protects sessions and encrypts MFA data.
Preserve the original bytes when adopting Infisical. `OG_SECRET_KEY` uses the
literal bytes of its env value and does not decode base64. Passing an encoded key
through that variable would change the effective key.

For an installation using the generated binary key:

1. Back up and verify the current configuration and complete application volume.
   Import the existing key as canonical base64 into a dedicated Infisical project,
   environment `prod`, path `/`, key `OPENGIST_SECRET_KEY_BASE64`. Do not rotate it.
2. Authenticate the Infisical CLI. Use a project-scoped reader identity for
   unattended staging and protect its bootstrap credentials outside the container.
3. Create an owner-only staging directory and fetch a fresh candidate:

   ```sh
   python3 stage-infisical-key.py --domain https://secrets.example.com \
     --project-id YOUR_PROJECT_ID --output /private/opengist/key.candidate
   ```

4. Compare the candidate with the original binary file privately. Install it at
   `secrets/opengist-secret.key` with mode `0600`, readable by the configured
   container UID. Restrict the parent directory to `0700`. This directory is
   ignored by Git. Keep `OG_SECRET_KEY` unset in every effective config source.
5. Opt in to the read-only file mount:

   ```sh
   docker compose --env-file stack.env \
     -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
   docker compose --env-file stack.env \
     -f docker-compose.yml -f docker-compose.infisical.yml \
     up -d --no-deps --pull never opengist
   ```

Use both files for subsequent operations. A missing cache fails rather than
creating a directory or silently generating a different key. The original volume
key remains intact beneath the mount for recovery. Preparation never fetches or
creates this cache. The helper rejects incorrect encoding, a non-32-byte key,
a missing binary key or unsupported secret names, unsafe output permissions and
existing destinations. Supported OAuth secrets may coexist with the binary key.

The deployed cache supports restarts and recreation without contacting Infisical.
Refreshes stage a new candidate and require a verified replacement and container
recreation to take effect. Failed staging leaves the deployed key unchanged.
Existing installations using a literal `OG_SECRET_KEY` need a separately matched
key delivery contract. Do not apply the binary conversion to them. Provider client
secrets use the OAuth delivery contract below.

## Native OAuth sign-in

OpenGist supports OpenID Connect and Gitea in addition to local credentials. Use
`OG_EXTERNAL_URL` as the canonical public HTTPS origin before registering clients.
Keep the original session/MFA key unchanged when adding providers.

For an Authentik client, enable the authorization-code grant, use a confidential
client, and register the strict callback
`https://gist.example.com/oauth/openid-connect/callback`. Preserve the existing
homelab authentication flow and owner access policy. Request the standard
`openid`, `email` and `profile` scopes. An empty allowed-grant list rejects sign-in
with `invalid_grant`. Configure `OG_OIDC_PROVIDER_NAME`, `OG_OIDC_CLIENT_KEY` and
`OG_OIDC_DISCOVERY_URL` using the new provider's actual discovery URL.

For Gitea, create a confidential OAuth application with the strict callback
`https://gist.example.com/oauth/gitea/callback`. Configure `OG_GITEA_CLIENT_KEY`,
`OG_GITEA_URL` and optionally `OG_GITEA_NAME` for the intended instance.

Store `OG_OIDC_SECRET` and/or `OG_GITEA_SECRET` in the same Infisical project as
`OPENGIST_SECRET_KEY_BASE64`. Keep client IDs, provider URLs and display names in
`stack.env`. Stage the provider secrets separately in an owner-only directory:

```sh
python3 stage-infisical-oauth.py --domain https://secrets.example.com \
  --project-id YOUR_PROJECT_ID --output /private/opengist/oauth.env.candidate
```

Verify the candidate privately and install it as `secrets/oauth.env`, mode `0600`,
readable by the container UID. Opt in to `docker-compose.oauth.yml` alongside the
base Compose file and `docker-compose.infisical.yml`. Managed deployments should
update their actual owning definition. Preparation never stages these files.
The cache preserves literal values and supports recreation without Infisical.

Verify both the authorization redirect and the completed callback in a browser.
A visible sign-in button or a successful redirect does not prove code exchange
works. The user may need to complete provider authentication or account linking.
Never reset an existing password or mark an identity verified just to pass a
migration check. If an instance has no user records before maintenance, record
that baseline rather than claiming an old password account was recovered.

## Backup and upgrade

Before changing a live installation:

1. Record its image ID, deployment files, environment, mounts and application
   baseline. Stop only OpenGist, then back up the complete volume, configuration
   and any external key cache to private storage outside Git.
2. Restore into isolated storage. Compare file hashes, ownership and permissions.
   Check SQLite integrity and all existing account, gist, settings and token
   records. Verify repositories with `git fsck --full` and preserve the exact
   session/MFA key and SSH host keys. OpenGist recreates its executable and config
   symlinks at startup. Compare their targets and permissions separately from
   recreation timestamps.
3. Rehearse the reviewed image against a disposable restored copy with no outbound
   network, published ports or production mounts. Confirm representative login and
   gist operations there. Preserve the untouched restore for rollback.
4. Update only OpenGist through its actual deployment owner. Verify health, web
   access, records, repositories, key preservation and a cache-only recreation if
   adopting Infisical. An empty instance should retain its empty account/gist
   baseline; do not seed test accounts into production.
5. If preservation fails, stop the updated app and restore the verified volume and
   configuration with the original compatible image. Verify recovery. Retain
   backups if verification is inconclusive. After success, remove only temporary
   backup and restore copies created for the operation.

[Version 1.15.3](https://github.com/thomiceli/opengist/releases/tag/v1.15.3) fixes
transactional database migrations and several form, OAuth and rendering defects.
Never remove the named volume as part of a routine update.
