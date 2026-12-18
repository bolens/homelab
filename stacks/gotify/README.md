# Gotify

Authenticated push notifications with separate applications for monitoring, image updates, and workflow approvals.

**Website:** https://gotify.net/
**Docs:** https://gotify.net/docs/
**GitHub:** https://github.com/gotify/server

## Prepare and deploy

1. Run `./prepare-stack.sh`. It preserves existing files, ensures external networks, synchronizes `stack.env` to `.env`, and never starts containers.
2. Edit the private `stack.env`. Set a unique admin password before deployment. Create one application per producer and five Alertmanager categories. Put the application tokens in the corresponding private producer configuration and GOTIFY_TOKEN_* variables. Use a separate random GOTIFY_BRIDGE_TOKEN for Alertmanager authorization.
3. Review `caddy_snippet.conf`, replace placeholder hostnames, and import it into Caddy only after authentication is ready.
4. Validate and deploy explicitly:

   ```bash
   docker compose --env-file stack.env config --quiet
   docker compose --env-file stack.env up -d
   docker compose ps
   ```

## Access and persistence

Caddy on `ingress-admin`, upstream `gotify:80`. No host port is published.

- `gotify_data` at `/app/data`.

Images are pinned by version and digest in Compose. Configure timezone through `stack.env`. The generated catalog metadata is in `stack.yaml`.

## Notification migration

Gotify replaces the [retired](../../documents/RETIRED-STACKS.md) ntfy stack. Its application tokens and message API are different. Old ntfy users, subscriptions, cache, and tokens are not imported. Keep the original ntfy volumes for historical access and rollback.

- Uptime Kuma: change the existing notification to type `gotify`, set `gotifyserverurl=http://gotify:80`, `gotifyapplicationToken` to its dedicated application token, and `gotifyPriority=5`. Keep its row ID and monitor bindings. Keep the existing SMTP fallback. Kuma must share `telemetry`.
- Diun: set `DIUN_NOTIF_GOTIFY_ENDPOINT=http://gotify:80` and `DIUN_NOTIF_GOTIFY_TOKEN` to its token. Remove only the old ntfy notifier variables.
- Watchtower: use `gotify://gotify:80/APPLICATION_TOKEN?disabletls=yes`. Keep a stopped Watchtower stopped.
- n8n: use the migrated restart approval template with an HTTP Header Auth credential named `Gotify Application`, header `X-Gotify-Key`. Approval and dismissal are Markdown links to the expiring Wait URL. No workflow is automatically activated.
- Changedetection.io: configure the Apprise notification URL `gotify://gotify/APPLICATION_TOKEN`. Use `gotifys://notify.example.com/APPLICATION_TOKEN` for a TLS route. Keep tokens out of exported watches.

### Alertmanager adapter

The companion accepts `POST /alertmanager/{channel}` on port 8080, where channel is `alerts`, `alerts-infra`, `alerts-blackbox-critical`, `alerts-blackbox-warning`, or `alerts-alloy`. Require `Authorization: Bearer <GOTIFY_BRIDGE_TOKEN>`. It converts firing/resolved groups into readable Gotify messages with severity priorities and annotation text. It publishes using a separate application token per channel. There are no host ports or Caddy routes for this adapter. Configure Alertmanager's `authorization.credentials_file` using its private `secrets/gotify-webhook-token` file. Invalid credentials, malformed requests, unknown channels, and failed Gotify delivery are errors, allowing Alertmanager to retry.

### Before cutover

Record producer configuration, images, message/monitor/workflow counts and persistent mounts. Quiesce affected writers, back up the complete state and private config outside Git, restore copies in isolation, and verify hashes and database integrity. Test each active producer and the HTTPS/WebSocket route before stopping ntfy. Preserve monitor history, workflow activation state, fallback routes and original ntfy data. On failure, restore verified prior config/state with compatible original images and restart ntfy. Remove only operation-created backup/restore copies after successful acceptance.

### Clients and access

Use the Gotify web UI or a compatible Gotify client with your server URL. Existing ntfy phone subscriptions do not transfer. Native Gotify API authentication protects producers and WebSocket clients. A browser-only SSO challenge over `/message` or `/stream` prevents native clients from connecting. Preserve Gotify token authentication on those routes. Caddy proxies WebSockets automatically.

Reload an already-open web client after creating applications through the API.
The message refresh button does not refresh its cached application list. New
messages can otherwise show an unknown application and a broken logo until reload.

## Verification, upgrades, and recovery

Check container health, open the application through its intended route, and complete an authenticated application operation. A passing health probe does not prove onboarding, external provider access, notification delivery, or device playback.

Before upgrades, record the exact image and configuration and back up all declared persistent volumes and private environment files with writers quiesced or application-consistent methods. Restore copies in isolation and verify database integrity, file hashes, and representative records. Preserve credentials and encryption keys with their matching data. Do not assume an older image can read an upgraded database. If verification fails, stop the changed service and restore verified state with the original compatible image. Never use `docker compose down -v` during routine maintenance.

## Optional Authentik notification plugin

The reviewed [Authentik plugin](https://github.com/ckocyigit/gotify-authentik-plugin) formats identity events as readable notifications. `plugins.lock.json` pins its v3.1.1 source commit, amd64 release binary checksum, Gotify version, and Go compiler. The plugin was validated against Gotify 3.1.1 with Go 1.26.0 and matching shared module versions. Recheck loader compatibility whenever the server or plugin version changes.

Run `./install-authentik-plugin.sh` explicitly to stage the verified binary, then deploy with `docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.plugins.yml up -d`. The binary directory is ignored by Git and mounted read-only. Preparation does not download or enable plugins. Back up and verify the current Gotify data before enabling a plugin.

Enable the plugin for the intended administrator in Gotify. Configure an Authentik generic webhook transport using that user's private plugin webhook URL. Keep webhook mappings empty unless an explicitly reviewed mapping is required. Create a dedicated failed-login event policy and rule for the existing administrator group, with send-once delivery. Preserve other rules and transports. Do not enable generic event dumping or notify on every successful login by default. The plugin URL is a credential and belongs only in private Authentik configuration.

## Additional event sources

Use separate application tokens for each producer. Native integration examples
are documented with their owning stacks:

| Application | Source and selected events | Overlap control |
| --- | --- | --- |
| `disk-health` | [Scrutiny](../scrutiny/README.md#optional-gotify-disk-health-notifications) SMART failures | Repeat notifications disabled; thresholds preserved |
| `media-requests` | [Seerr](../seerr/README.md#optional-gotify-request-notifications) approval-needed requests, processing failures and new/reopened issues | No library-availability or service-availability events |
| `security-decisions` | [CrowdSec](../crowdsec/README.md#optional-gotify-local-remediation-notifications) local remediation alerts | One sender per matching profile; 30-second/10-alert batches |
| `video-archive-jobs` | [TubeArchivist](../tubearchivist/README.md#optional-gotify-task-notifications) download and index-backup results | One destination per selected task; empty results stay silent |
| `audiobookshelf-failures` | [Audiobookshelf](../audiobookshelf/README.md#optional-gotify-failure-notifications) backup failures and disabled podcast feeds | No successful backups, episode downloads or repeated RSS failures |

Keep one owner per event. Restic failure, incomplete-backup, missed-backup and
maintenance alerts already use the existing Uptime Kuma push monitor. Bind that
monitor to the existing Gotify notifier and test its notification provider without
changing the production heartbeat. Preserve its SMTP fallback and monitor history.
Do not add a second Restic sender or enable Backrest scheduling for the same jobs.

Tautulli supports Gotify natively. Create a dedicated `media-events` application,
then configure a Gotify notification agent with the HTTPS server URL and its
application token. Enable recently added media and playback errors. Leave playback
start/stop and server availability triggers off to avoid noisy playback alerts and
duplicate uptime notifications. Preserve grouping of recently added episodes and
music. Use its native test notification and confirm the message in Gotify.

Komodo requires a webhook adapter. The optional `docker-compose.events.yml`
adds `gotify-events` on `ingress-admin`, without published ports or a Caddy route.
Create a dedicated `repository-deployments` Gotify application, set
`GOTIFY_TOKEN_KOMODO` and a random `GOTIFY_EVENTS_TOKEN` of at least 32 characters
in private `stack.env`, and initialize the optional volume for UID/GID 65534:

```bash
docker volume create gotify_gotify_events
docker run --rm --user 0:0 --entrypoint python \
  -v gotify_gotify_events:/state \
  python:3.13.13-alpine3.22@sha256:e81548ac35b07a3bd4805f275107592ef458b1e893c0e04d45aedaa19416cca5 \
  -c 'import os; os.chown("/state", 65534, 65534); os.chmod("/state", 0o700)'
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.events.yml up -d --no-deps gotify-events
```

In Komodo, create one enabled Custom alerter pointing to
`http://gotify-events:8080/komodo/ADAPTER_CAPABILITY_TOKEN`. Treat this URL as a
credential. Select `BuildFailed`, `RepoBuildFailed`, `ProcedureFailed`,
`ActionFailed`, and `StackAutoUpdated`. Keep server/container availability, image
availability and routine scheduled-run alerts with existing monitoring. Test with
Komodo's Test Alerter action, which does not run a deployment. This configures
notifications only and does not enable automatic updates or import resources.

The adapter accepts only these event types plus native test messages, strips
arbitrary logs, and retains the last 10,000 successfully delivered event hashes in
`gotify_events` to suppress repeated payloads across restarts. Failed delivery is
an HTTP error. A delivery accepted by Gotify followed by a lost response can still
be repeated. Include the deduplication volume in backups if that history matters.
Preparation never downloads or starts this adapter. Before changing an existing
deployment, back up private configuration and application state, verify isolated
restores, and preserve existing app IDs, tokens, clients, messages and plugins.

### Audiobookshelf adapter

Audiobookshelf sends Apprise API payloads rather than Gotify messages. The optional
`docker-compose.audiobookshelf.yml` extends the existing events/forge deployment
without adding a port, network or public ingress. Set separate random
`GOTIFY_AUDIOBOOKSHELF_SECRET` and `GOTIFY_TOKEN_AUDIOBOOKSHELF` values in private
`stack.env`. The capability must contain at least 32 characters. Preserve all
previous overrides and explicitly recreate only `gotify-events`:

```bash
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.events.yml -f docker-compose.forge.yml \
  -f docker-compose.audiobookshelf.yml up -d --no-deps gotify-events
```

Configure Audiobookshelf's Apprise API URL as
`http://PRIVATE_VPN_IPV4:18081/audiobookshelf/CAPABILITY_TOKEN`. Verify that its
container can reach the existing private VPN callback. Do not add a public Caddy
route. The adapter accepts only the two event markers and exact titles documented
in Audiobookshelf's README. It never follows payload URLs and sends only to the
fixed internal Gotify endpoint using that producer's token.

Identical title/body messages are suppressed for five minutes using the separate
`audiobookshelf.db` ledger in the existing `gotify_events` volume. Later failures
remain reportable. Audiobookshelf supplies no event ID, so this is a bounded retry
window, not permanent deduplication. A lost response after accepted delivery can
still produce a duplicate. Failed delivery remains retryable. Include this ledger
in state backups and test each native notification configuration before enabling it.

### Gitea and Woodpecker

`docker-compose.forge.yml` extends the existing event adapter with one signed
Gitea webhook endpoint, `/gitea`. It publishes port 18081 only on the explicitly
chosen `GOTIFY_EVENTS_BIND_IP`. Use a private VPN IPv4 address reachable from the
Gitea host. Never use a wildcard, LAN-wide or public bind address. There is no
Caddy route or IPv6 publication. Verify reachability from Gitea and rejection on
other host addresses. When the Gitea host reaches this host over a dedicated private link and
falls back to a VPN, add `docker-compose.forge-fallback.yml` after the forge
file. It publishes the same port on `GOTIFY_EVENTS_FALLBACK_BIND_IP` as well, so
the webhook keeps working when traffic to the link address is redirected to the
VPN address. Both addresses follow the same rules. Gitea authenticates every payload using HMAC-SHA256 with
`GOTIFY_GITEA_SECRET`, a random secret of at least 32 characters. Unsigned,
incorrectly signed and oversized requests are rejected. Request paths, headers,
PR bodies, commit messages and CI logs are not logged or forwarded.

Create separate `gitea-events` and `woodpecker-ci` Gotify applications. Set
`GOTIFY_TOKEN_GITEA`, `GOTIFY_TOKEN_WOODPECKER`, and the exact HTTPS
`WOODPECKER_PUBLIC_URL` in private `stack.env`. Set `WOODPECKER_NOTIFY_TOKEN` to a
native API token for an existing account with access to the repositories to watch.
The token retains that account's permissions and must remain private. The poller
only makes GET requests to Woodpecker's internal API. Deploy explicitly:

```bash
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.events.yml -f docker-compose.forge.yml \
  up -d --no-deps gotify-events gotify-woodpecker
```

Append `-f docker-compose.forge-fallback.yml` after the forge file to add the
fallback address.

Create exactly one active Gitea **system** webhook of type Gitea. Its URL is
`http://PRIVATE_VPN_IPV4:18081/gitea`, content type JSON, with the same signing
secret. Select `release`, `pull_request`, and `status` events. If Gitea's outbound
webhook policy blocks the private destination, add that exact receiving IP to
`[webhook] ALLOWED_HOST_LIST`, preserving its existing entries. Do not allow all
private addresses or disable destination validation. The private VPN encrypts
the callback transport. Native Gotify clients keep their existing HTTPS route.

When creating this hook through Gitea 1.27's REST API, put
`"is_system_webhook": "true"` inside the `config` object. A `type=system` query
parameter does not select the scope for creation. Verify the resulting hook with
`GET /api/v1/admin/hooks?type=system` and confirm there is no duplicate default
hook. Gitea expands the PR event selection into related PR event types; the
adapter still forwards only opened, reopened and merged PRs.

Gitea notifications cover PRs opened, reopened and merged, plus published
releases. Pushes, mirror updates, PR edits, routine successes and non-Woodpecker
statuses are ignored. Woodpecker 3.18 sends workflow results to Gitea's commit
status API. The adapter accepts failures/errors with the `ci/woodpecker/` context
and a pipeline URL on the configured Woodpecker origin. It sends one failure per
repository and pipeline, even when several workflow steps fail or Gitea retries
with another delivery ID. It does not send an additional Gitea notification for
the same CI status. No per-workflow notification plugin is needed.

Woodpecker compiler errors can occur before it publishes a commit status. The
companion `gotify-woodpecker` polls the account's active repositories every 30
seconds to cover errors and failures missed by the webhook. It uses the same
pipeline identity and SQLite write transaction as the webhook, so concurrent
deliveries from the two processes produce one message. Existing completed
pipelines are not replayed when the poller is first enabled. Its start cutoff
and successful-poll checkpoint persist across restarts. It scans completion
times with a five-minute overlap and a day of creation history, paginates up to
10,000 recent pipelines per repository, and marks its health stale if API access
or pagination fails. Jobs created over a day before the polling checkpoint rely
on their native commit statuses. Include the existing shared `gotify_events`
volume in backups. A custom Woodpecker status context bypasses the webhook filter
but remains covered by API polling within that window.

Test the complete path with an operation-owned disposable private repository:
publish a test release, activate only that repository in Woodpecker, and commit a
tiny `skip_clone` workflow that intentionally exits unsuccessfully without
deployment commands. Confirm one message in each application. Replay equivalent
signed events and a second workflow failure for the same pipeline, then restart
only the adapter and replay again. Message counts must remain unchanged. Also
test missing/invalid signatures, ignored push/success events, and an intentional
configuration error delivered by the API poller. Remove the
disposable CI repository and Gitea repository after acceptance. Preserve existing
hooks, pipelines, repositories, credentials and the adapter's deduplication state.
