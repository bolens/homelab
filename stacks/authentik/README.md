# authentik – identity provider / SSO

[authentik](https://goauthentik.io/) provides OIDC, OAuth2 and SAML for self-hosted
applications.

This example targets **2026.8.5**, with matching digest-pinned server and worker
images, PostgreSQL 18, and shared file storage under `/data`.

**Existing installations:** do not apply this final Compose definition directly
to an older release. Follow [the sequential upgrade procedure](#upgrading-existing-installations)
before replacing its Redis and `/media` layout.

## Fresh installation

1. Run `./prepare-stack.sh`. It copies missing examples and ensures external
   networks without starting containers. Preserve existing runtime configuration.
2. Edit `stack.env`. Generate `AUTHENTIK_SECRET_KEY` once with
   `openssl rand -base64 50` and a unique `PG_PASS` with `openssl rand -base64 24`.
   Keep the PostgreSQL names/password aligned with `AUTHENTIK_POSTGRESQL__*`.
   Set `AUTHENTIK_WEB__BASE_URL` to the canonical HTTPS origin, without a path.
3. Review `caddy_snippet.conf`, private DNS, TLS trust and public access policy.
   Caddy reaches `authentik-server:9000` on `ingress-sensitive`; no host port is
   published. Verify Caddy's direct network is trusted for forwarded headers.
4. Validate synthetic examples separately from live configuration. For the
   intended deployment, validate then start explicitly:

   ```bash
   docker compose --env-file stack.env config --quiet
   docker compose --env-file stack.env up -d
   ```

5. Complete the initial administrator setup yourself. For an existing instance,
   sign in with its existing account; do not reset keys or application data.

Preparation does not move media, change image versions, or start containers.
Keep `stack.env`, generated `.env`, private overrides and recovery material out of
Git. `--env-file` provides Compose interpolation; `env_file` injects app settings.

## Configuration

| Contract | Behavior |
| --- | --- |
| App images | Matching explicit 2026.8.5 server/worker digest |
| Database | PostgreSQL 18 with existing `authentik_pg18_data` and explicit PGDATA |
| Tasks/sessions | PostgreSQL; Redis is not required by this release |
| Storage | `authentik_data:/data`, including media at `/data/media`; shared templates |
| Proxy | Caddy on `ingress-sensitive`, upstream `authentik-server:9000` |
| SMTP | Optional provider/relay on `mail-clients`; preserve its verified settings |
| Worker | Existing Docker socket access for container-managed outposts |

Server and worker share database credentials, `AUTHENTIK_SECRET_KEY`, file storage
and templates. Preserve the original secret key: replacing it can break encrypted
configuration and signing material. Both services use the official 512 MiB shared
memory allocation. PostgreSQL receives only its database settings.

Current releases provide a **Base URL** under System → Settings. The initial
`AUTHENTIK_WEB__BASE_URL` setting uses scheme and host only. Do not rely on the
legacy example's `AUTHENTIK_HOST` as the server's canonical Base URL.
See [configuration](https://docs.goauthentik.io/install-config/configuration/)
and the [2026.8 Base URL change](https://docs.goauthentik.io/releases/2026.8/#base-url-system-setting).

The whole-site Caddy proxy includes `/files`, discovery, JWKS and OAuth endpoints.
Authentik 2026.8 trusts forwarded headers only from
`AUTHENTIK_LISTEN__TRUSTED_PROXY_CIDRS`. Verify the actual direct Caddy address
against that comma-separated list; keep TLS verification and existing network
isolation. See [reverse proxy requirements](https://docs.goauthentik.io/install-config/reverse-proxy/).

## Upgrading existing installations

The `latest` tag is frozen at the 2025.2 series. Use explicit stable versions and
reviewed immutable digests. Authentik requires every intervening release series,
using the latest patch in each. From 2025.2.4, the reviewed sequence is:

```text
2025.4.4 → 2025.6.4 → 2025.8.6 → 2025.10.4 → 2025.12.6
→ 2026.2.7 → 2026.5.8 → 2026.8.5
```

Check [official upgrade rules](https://docs.goauthentik.io/install-config/upgrade/)
and each release's notes before changing an existing deployment. Preserve its
actual PostgreSQL engine and data path; upstream's PostgreSQL 16 example is not
a database downgrade procedure.

1. Record exact images, owning Compose/private overrides, environment, mounts,
   PostgreSQL roles, accounts/admin membership, flows/policies, signing-key hashes,
   outposts, templates and media. Measure backup size and free space first.
2. Quiesce writers and back up configuration, all affected persistent state and
   required encryption keys. Restore the database into isolated storage using its
   exact compatible engine. Compare table contents and verify file hashes,
   ownership, ACLs and extended attributes before proceeding.
3. Rehearse every phase on a restored copy with no production networks, Docker
   socket, host ports, external email or webhook delivery. Confirm protected
   identities, memberships, password/signing-key hashes and files after migrations.
4. Apply the same phases with matching server, worker and outpost versions.
   Before the 2025.8 worker transition, inspect and drain old Celery queues;
   never discard pending jobs to make the upgrade pass. The database must be UTF8.
5. At 2025.10, remove the Redis dependency and obsolete settings after the task
   migration passes. Account for increased PostgreSQL connection use. The default
   `email_verified` claim becomes false; preserve actual verification semantics.
6. Before 2025.12, check duplicate group names. Clone existing media into a new
   writable data volume at `/data/media`, preserving metadata and verifying
   contents. Keep the original media volume for rollback. Preserve templates.
   Review RBAC and group hierarchy migrations. Served file URLs move to `/files`.
7. In 2026.2, review custom expressions using the former `user.ak_groups` attribute.
   In 2026.5, verify the IPv6 wildcard listener is reachable from the IPv4 proxy.
   In 2026.8, verify forwarded-header trust and configure the correct Base URL.
8. Verify migration completion, server/worker health, owner login, administrator
   access, protected records/files, and one app-originated email actually received
   by its intended owner. Healthy containers alone do not establish preservation.

Authentik does not support downgrading a migrated database. If a phase fails,
stop the new app and restore the verified compatible database/files/configuration
with the prior image. Verify recovery before resuming. Never run an old binary
against the upgraded schema or use `docker compose down -v` as routine recovery.
After acceptance, remove only this operation's temporary backup/restore copies;
preserve existing backups, retention policies and detached original volumes.

## Integrations

Create a separate application/provider pair for each relying application. Register
its exact HTTPS authorization callback and use the provider's discovery URL and
scoped client credentials. Keep credentials outside Git. Retain owner login while
piloting SSO; enable enforcement only after successful login and recovery proof.
Refer to [application/provider documentation](https://docs.goauthentik.io/add-secure-apps/).

For independent upstream sign-in, register separate Google and GitHub OAuth apps
directly with Authentik. Their callbacks are
`https://sso.example.com/source/oauth/callback/google/` and
`https://sso.example.com/source/oauth/callback/github/` when those source slugs are
used. Request only Google's email/profile scopes and GitHub's `read:user` and
`user:email` scopes. Repository and organization access are unnecessary for login.

Link each source while authenticated as the existing local owner. Keep identifier
matching, disable automatic enrollment and email-based account matching, preserve
the local primary email and groups, and restrict the source authentication flow
to the intended owner. Verify a real login retains the same account and permissions
before exposing the source on the normal login page. Retain local recovery login.
Google's basic Sign in with Google scopes are exempt from its testing-mode user
restriction, so its test-user list is not an owner access control. Enforce access
in Authentik. See [Google's audience rules](https://support.google.com/cloud/answer/15549945).

## Email / SMTP

Use `AUTHENTIK_EMAIL__*` environment settings from the example. Verify the relay's
actual listener, sender allowlist and TLS/authentication requirements before use.
A relay may use port 25 for trusted Docker clients; do not assume port 587. Keep
provider credentials private and never disable certificate validation to mask a
trust error. If the relay targets Mailpit, messages remain there instead of reaching
an external inbox. See [Postfix](../postfix/README.md) and
[shared resources](../../documents/SHARED-RESOURCES.md).

After SMTP or application changes, trigger the native email test or owner recovery
flow and confirm receipt and link hostname. Server acceptance or an SMTP success
response alone does not prove inbox delivery. See
[Authentik email configuration](https://docs.goauthentik.io/install-config/email/).

## Troubleshooting

Check the failed hop: browser/DNS/TLS, Caddy, server, worker, PostgreSQL and storage.
Inspect bounded logs and migrations before restarting anything. The former
Celery/Redis heartbeat recovery applies only to pre-2025.10 deployments. On current
releases, verify PostgreSQL connectivity/task health and writable `/data` storage.
An endless loading page after 2026.8 can indicate incorrect forwarded-header trust.

## Invitation-only enrollment and recovery

To give a household member an account without opening self-registration, use a
dedicated enrollment flow bound to an invitation stage that refuses requests
without a valid invitation. A typical sequence:

1. Invitation stage (`continue_flow_without_invitation: false`).
2. Prompt stage: username, password and repeat, plus a password policy.
3. User write stage: create the user inactive and add them to the household group.
4. Email stage: the account confirmation template, activating the user on success.
5. Authenticator validation with `not_configured_action: configure` (WebAuthn or TOTP).
6. User login stage with the chosen session duration.

Create each invitation in **Directory → Invitations** for that flow. Make it
single-use with an expiry, and set fixed data
`{"email": "<address>", "name": "<name>"}` so the address cannot be edited.
authentik does not email invitations; send the link yourself. A single-use
invitation is consumed as soon as the invitation stage accepts it, so an
abandoned sign-up needs a new invitation.

Applications admit the household by adding a group binding and setting the
application's policy engine mode to `any`. The owner's user binding stays.
Verify that the owner and a group member pass and that other users and
anonymous requests fail.

For password recovery, apply the shipped
`blueprints/example/flows-recovery-email-mfa-verification.yaml`. Set the brand's
recovery flow and the identification stage's `recovery_flow` so the login page
shows the link. Change `default-recovery-mfa` to `not_configured_action: deny`,
so control of an inbox alone cannot reset an account without MFA.

## Custom image static assets

Overlay or source builds must leave `/web` readable by the runtime user
(uid 1000). A build workspace prepared under `umask 077` produces `0700`
directories, and `COPY` keeps those modes. authentik then returns 404 for
assets such as `/static/authentik/sources/<provider>/light.svg` (login-button
icons) and `/static/dist/assets/images/*`. Normalize modes in the image
(`COPY --chmod`, or `chmod -R a+rX /web` as root before switching users) and
check the built image:

```sh
docker run --rm --entrypoint sh <image> -c 'find /web -type d ! -perm -o+rx | wc -l'
```

The result must be `0`. Running `chmod` inside a live container is only a
temporary workaround; recreating the container from the same image brings the
404s back.

## Gotify failed-login notifications

The optional [Gotify Authentik plugin](../gotify/README.md#optional-authentik-notification-plugin) receives generic webhooks over the existing HTTPS route. Store its private webhook URL in a new notification transport, leave the mapping empty and enable send-once. Bind a dedicated `login_failed` event matcher to a new rule for the existing administrator group. Preserve other rules, transports and authentication flows. Verify the PostgreSQL backup by isolated restoration before adding these database objects. Test the native transport directly without broadcasting synthetic events through unrelated rules.
