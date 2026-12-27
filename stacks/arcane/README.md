# Arcane

Docker management through a local Manager and optional outbound agents. Initial installation replaces Portainer without moving application volumes. Optional updater adoption recreates selected workloads with their current image contents and verified data preserved.

**Website:** https://getarcane.app/
**Documentation:** https://getarcane.app/docs/
**Source and images:** https://github.com/getarcaneapp/arcane

## Prepare and deploy the manager

1. Run `./prepare-stack.sh`. It preserves existing `stack.env` and ingress snippets, refreshes the generated `.env` mirror and ensures `ingress-admin`. It starts no containers and fetches no credentials.
2. Set `ARCANE_APP_URL` in `stack.env` to the HTTPS origin. Generate a unique 32-byte encryption key for a new installation and store it in Infisical. Preserve that key for existing databases.
3. Stage the manager cache into an owner-only directory outside Git. Select it explicitly after the non-secret stack configuration so verified cached credentials take precedence:

   ```sh
   python3 stage-infisical-secrets.py --domain https://secrets.example.com \
     --project-id PROJECT_ID --role manager --output /private/arcane/manager.env
   docker compose --env-file stack.env --env-file /private/arcane/manager.env config --quiet
   docker compose --env-file stack.env --env-file /private/arcane/manager.env up -d
   ```

4. On a new installation, retrieve the generated initial administrator password privately from the data directory, or explicitly configure `ARCANE_DEFAULT_ADMIN_PASSWORD` for bootstrap. Replace the bootstrap password, store the accepted `ARCANE_ADMIN_PASSWORD` in Infisical and verify login before publishing ingress. Existing installations retain their account and password.
5. Edit the copied Caddy snippet, import it through the existing Caddy configuration, and add the matching Cloudflare DNS/tunnel route. Validate Caddy before reloading. Keep existing authentication policy. Native Arcane authentication protects management APIs on both proxy paths.

A manual installation can supply `ARCANE_ENCRYPTION_KEY` in private `stack.env` instead of a cache. Never maintain the generated `.env` independently. Do not put live credentials in examples or print rendered Compose models.

## Connect a remote host

Create an agent enrollment token in the manager and save it as `AGENT_TOKEN` in the same Infisical project. Preserve an existing pairing token during an upgrade. This portable variable name identifies the remote agent role. Generate a separate `AGENT_ENCRYPTION_KEY`. Set `ARCANE_MANAGER_API_URL` to the reachable HTTPS manager origin. Agents use outbound WebSockets and publish no ports.

On the agent host, copy this directory's standalone agent definition and use an owner-only cache:

```sh
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --role agent --output /private/arcane/agent.env
docker compose -p arcane-agent --env-file /private/arcane/agent.env \
  -f docker-compose.agent.yml config --quiet
docker compose -p arcane-agent --env-file /private/arcane/agent.env \
  -f docker-compose.agent.yml up -d
```

Supply `ARCANE_MANAGER_API_URL` through a separate private non-secret env input or the deployment environment. Do not combine the agent file with the manager definition. Use the same version on both hosts. If Cloudflare Access protects the browser hostname, provide a separately reviewed agent route or machine authentication that supports pairing and WebSockets. Do not bypass an existing owner policy.

## v3 migration and secret names

Upgrade through v2.17.1 or newer before v3. The v3 migration engine requires its
schema baseline and converts stored six-field cron schedules to five fields.
Verify the eight-hour update delay, exclusions, job enablement, timezone and
pruning intent after migration. The API now uses `/api/agents` and
`/api/agents/{id}` in place of the former environments paths.

Keep existing encryption-key and pairing-token values. The staging helper reads
stable Infisical role keys and emits native v3 names:

| Role | Infisical key | Runtime cache key |
| --- | --- | --- |
| Manager | `ENCRYPTION_KEY` | `ARCANE_ENCRYPTION_KEY` |
| Agent | `AGENT_ENCRYPTION_KEY` | `ARCANE_ENCRYPTION_KEY` |
| Agent | `AGENT_TOKEN` | `ARCANE_AGENT_TOKEN` |

Each role has its own cache. Never combine the manager and agent encryption-key
inputs. Non-secret settings use `ARCANE_APP_URL`, `ARCANE_MANAGER_API_URL`,
`ARCANE_AGENT` and `ARCANE_AGENT_TRANSPORT`. Analytics opt-out becomes
`ARCANE_ANALYTICS_ENABLED=false`. The agent definition retains WebSocket
transport for the existing HTTP/1.1 reverse-proxy path. Existing pairing tokens
remain supported; reusable enrollment tokens are available for new enrollments.

Rehearse schema and configuration migration on restored data without a host
Docker socket or external networking. Verify native authentication, stable
identities, all private Compose source hashes and automation settings before
updating the live manager and agent together. Rollback requires the previous
compatible image and its verified pre-migration state.

## Deployment policy

Use Arcane as the default deployer on every host. Give each deployment its own
project with one `compose.yaml`; keep secret values in owner-only `.env` and
`secrets/*.env` files inside the project, refreshed from Infisical, and reference
them rather than writing values into `compose.yaml`. The worker reads files only
inside its project directory.

Run a stack with standalone Docker Compose only when Arcane cannot own it:
Arcane's own manager and agents, and anything Arcane's connection depends on,
such as the VPN or DNS resolver it reaches the manager through. Record the
reason beside those Compose files.

## Runtime caches and permissions

The manager and each agent need their private role cache on every recreate, not
only at first deployment. Keep each cache at a durable private path that is
documented next to the deployment, never inside a dated operation folder that a
later cleanup may remove. Use mode `0700` for the directory and `0600` for the
file. Keep the agent's Compose definition free of resolved values: reference
`ARCANE_AGENT_TOKEN` and `ARCANE_ENCRYPTION_KEY` and pass the cache with
`--env-file`.

To rebuild a missing or stale cache, stage the role into a new private file with
`stage-infisical-secrets.py`, then compare its values with the running container
by hash, or compare `docker compose ... config --hash` with the container's
`com.docker.compose.config-hash` label. Install it only when they match. A
failed fetch leaves the accepted cache in place.

Project directories belong to the Arcane worker, UID `65532` in the official
images: directories `0700`, `compose.yaml`, `.env` and `secrets/*.env` `0600`.
The worker reads only inside its project directory, so every `env_file` entry,
including the `- path:` list form, must point inside it. An absolute path stops
Arcane from loading the project even while its containers keep running. After
copying files in, confirm that the project's compose endpoint loads and the
per-service config hashes still match the running containers.

Update the manager before its agents. Stop the writer, back up its data
directory with Restic, restore-check the SQLite files, then recreate it with the
same caches. v3 releases can add settings rows and remove empty legacy ones;
compare setting values rather than row counts.

## Runtime contract

| Surface | Contract |
| --- | --- |
| Manager | Digest-pinned 3.0.0 image, `arcane:3552` on external `ingress-admin`, no published host port |
| Agent | Separate digest-pinned 3.0.0 image, outbound connection, stack-local bridge |
| Authority | Direct Docker socket grants full host Docker control. Both services use host cgroup namespace for metrics, without privileged mode or host networking |
| Resources | Manager: 2 CPUs, 2 GiB memory, 512 PIDs. Agent: 1 CPU, 1 GiB, 256 PIDs |
| State | `arcane_data` and remote `arcane_agent_data` hold native SQLite databases, session signing material and managed projects |
| Readiness | Manager `./arcane health` checks `/api/health`; authenticated agent connection and Docker inventory prove remote management |
| Secrets | Dedicated Infisical project, `prod:/`; restricted local caches allow offline recreation |

Existing containers appear through Docker inventory. Checkout-based deployment wrappers remain authoritative until a project is explicitly adopted. After adoption, use its private Arcane Compose source; running an older wrapper can restore immutable references and disable automatic updates. Projects created in Arcane live in its data volume by default. To manage an existing Compose project directory, deliberately mount its verified host root at the same absolute path and set `ARCANE_PROJECTS_DIRECTORY`. Review permissions and every relative bind first. Do not grant broad checkout writes or automatically adopt external projects merely to populate the UI.

When adopting an existing container, keep operator configuration separate from
image-generated build metadata. For example, leave Immich's `IMMICH_BUILD*` and
`IMMICH_SOURCE_*` variables inherited from its image. Copying those defaults into
a project's explicit environment leaves build references and commit metadata
stale after image updates. Remove a frozen value only after verifying it matches the prior image's
default, then compare the application-reported version with the running image.
Check the version components rather than requiring the entire API response to
match an older schema; additional response fields do not indicate a mismatch.

## Secrets and rotation

Store `ENCRYPTION_KEY`, `AGENT_ENCRYPTION_KEY`, `AGENT_TOKEN` and `ARCANE_ADMIN_PASSWORD` in a dedicated project. The staging helper fetches only the selected runtime role, writes a new mode-0600 cache and refuses overwrites or incomplete results. `--profile` selects an existing authenticated CLI profile. Infisical is canonical. Caches and native application records remain required runtime consumers.

For refresh, stage into a new candidate path, verify exact vault read-back and coordinate any changed native credential before atomically installing it. Failed fetches preserve the existing cache and running containers. Password changes happen through Arcane, pairing changes through its environment configuration. Changing the encryption key without a supported migration can make stored credentials unreadable. Follow [Infisical delivery](../../documents/INFISICAL-DELIVERY.md).

## Retire Portainer and verify

Back up and restore-check the old manager's app data and deployment configuration through the existing [Restic workflow](../../documents/BACKUP-AND-RECOVERY.md). Verify owner login and compare Arcane container IDs with Docker on each host. Confirm unauthenticated management calls are denied, TLS validates, and the agent stays connected after a cache-backed recreation.

Only then disable automatic restart and stop the former server and agent. Remove or replace their active ingress routes after preserving configuration. Keep old data volumes and encrypted recovery points. Do not delete managed application stacks, volumes or images. Rollback restores the former restart policy, configuration and ingress and starts only those management components. Arcane's database is separate from Portainer's database.

## Backup and upgrades

Back up each named volume, accepted runtime caches, Compose inputs and ingress configuration. Quiesce the relevant Arcane writer or use an application-consistent SQLite backup. Retain session key material with the database and encryption key. Restore into isolated storage and check SQLite integrity, record counts and exact credential availability. Keep an independent recovery copy of Infisical bootstrap credentials.

Before an upgrade, review release notes, verify a current Restic recovery point and update both image pins together. Verify health, login and both host inventories. A healthy container alone does not establish preservation. Restore the previous compatible image and verified state if data checks fail.

## Monitoring

Uptime Kuma checks the public `/api/health`, the manager container through its read-only Docker proxy, and the remote agent through a native host-health push. Keep existing notification mappings. Prometheus Blackbox probes the public interface and health endpoint with matching critical alert selectors. Retire former Portainer targets and pause its Kuma monitors only after the new checks pass. Preserve historical heartbeats and update Grafana navigation to the manager hostname. Labels allow the existing Docker log collector to discover both components.

## Optional native automations

Configure each environment separately through its Automations tab. The operational profile uses hourly image checks and installs, an eight-hour delay from first detection, bounded auto-heal with at most two restarts per hour, and weekly vulnerability scans limited to one worker, one CPU and 1 GiB memory. Retain guarded workflow exclusions and manually stopped services. Image auto-patching is separate and remains disabled for custom builds.

For infrequent image housekeeping, enable only image pruning, choose unused images older than `168h`, and schedule roughly every four days. Keep container, volume, network and build-cache pruning disabled when retaining recovery resources. Docker protects images referenced by existing containers. A cron day-of-month step is approximate across month boundaries.

The update delay does not enable immutable references. Arcane skips `@sha256` and image-ID references. To adopt an upstream application, verify its app-data recovery point, preserve the exact current image and runtime contract, and move live ownership to a private single-file Compose project with explicit version tags and `com.getarcaneapp.arcane.updater.strategy=auto`. Set `pull_policy: missing` for adopted application services: `never` prevents Arcane from installing updates even when its job and labels are enabled. Keep database and custom-build siblings under their existing policies. Register that source with Arcane and verify the effective container policy and updater dry run. Keep committed examples pinned for Dependabot and treat the previous live wrapper as recovery input after adoption. Do not silently strip digest pins across stateful services. Version policy defaults stay within the current major version, or current minor for pre-1.0 versions.

Exclude custom-built image cohorts and patched extensions from automatic installation. Keep update visibility enabled, and monitor their original Dockerfiles, upstream application pins and source-update pull requests. Arcane cannot infer every upstream change behind a locally rebuilt image. A separate read-only custom-image watch can report releases requiring patch review and rebuilds. An enabled updater job alone does not prove every application's source is adopted.


Adoption changes the live image reference without pulling new content. Record and
compare the image ID, environment, GPU requests, ports, network addresses and
aliases, mounts, resource limits and application records before acceptance.
Keep stopped initialization services out of routine deployment. Put retained
initialization definitions behind a manual recovery profile and keep their
original wrappers available. For images
with their own startup downloader, use the bundled application version so a
restart cannot bypass Arcane's delay. Retain the original configuration and a
verified compatible recovery image.

A service using an ephemeral database needs a separate persistence migration
before recreation. Mailpit uses its named data volume and `MP_DATABASE`; capture
and restore-check the old live database and WAL before stopping an older
temporary-file deployment. An in-memory database needs a supported native
export before stopping. Elasticsearch recovery needs a native
snapshot and an isolated compatible restore, in addition to application files.
Media, downloads and model payloads stay in place and receive bounded inventory
and hash checks; application-data backups do not establish media recovery.

Separate application records from disposable state when checking preservation.
For Plex, verify the primary library and watch-state databases with its bundled
SQLite engine. Expired television-guide rows can change during startup. For
Immich, regenerated `.immich` mount probes are separate from photo originals.
For IPFS, verify identity, direct and recursive pins, the mutable-filesystem root
and protected blocks while allowing unpinned cache blocks to expire.
For Lidarr, distinguish manually added albums and valid file bindings from
automatic catalog refresh and orphan cleanup. Investigate a row-count decrease
before classifying it as lost user data.

The v3 outbound agent has no HTTP listener. Its shared CLI `health` command
therefore cannot check agent readiness. The agent Compose file disables that
HTTP probe; monitor its connection and authenticated inventory through the
manager's `/api/agents` routes. The manager retains its native health check.
