# Woodpecker CI – lightweight CI/CD

[Woodpecker CI](https://woodpecker-ci.org/) is a lightweight, Docker-native CI/CD system. This stack runs a Woodpecker server with Postgres, designed to integrate with your `gitea` stack as the Git provider.

**Website:** https://woodpecker-ci.org/
**Docs:** https://woodpecker-ci.org/docs/
**Docker images:** `woodpeckerci/woodpecker-server`, `woodpeckerci/woodpecker-agent`

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set `POSTGRES_PASSWORD` and the same password inside `WOODPECKER_DATABASE_DATASOURCE` (see the `REPLACE_DB_PASSWORD` placeholder in the example).
   - Set `WOODPECKER_GITEA_URL`, `WOODPECKER_GITEA_CLIENT`, `WOODPECKER_GITEA_SECRET`, and `WOODPECKER_AGENT_SECRET`.
   - Optional: `WOODPECKER_HOST` (public Woodpecker URL for OAuth redirects).
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Migrating from the old layout** (`WOODPECKER_DB_PASSWORD` only)

   If your `stack.env` still has `WOODPECKER_DB_NAME` / `WOODPECKER_DB_USER` / `WOODPECKER_DB_PASSWORD` but not the Postgres-native variables, add:

   - `POSTGRES_DB` and `POSTGRES_USER` (usually `woodpecker` / `woodpecker`),
   - `POSTGRES_PASSWORD`, same value as the old `WOODPECKER_DB_PASSWORD`,
   - `WOODPECKER_DATABASE_DRIVER=postgres`,
   - `WOODPECKER_DATABASE_DATASOURCE=postgres://woodpecker:YOUR_PASSWORD@woodpecker-postgres:5432/woodpecker?sslmode=disable`.

   Then remove the obsolete `WOODPECKER_DB_*` lines if you like, and recreate the stack (`docker compose up -d --force-recreate`).

4. **If you see `pq: password authentication failed` (28P01)**

   Postgres only applies `POSTGRES_PASSWORD` on **first** volume init. If the role password no longer matches `stack.env`, fix it with:

   ```bash
   docker exec -i woodpecker-postgres psql -U woodpecker -d woodpecker -c "ALTER USER woodpecker WITH PASSWORD 'same-as-POSTGRES_PASSWORD-in-stack-env';"
   docker compose up -d --force-recreate server
   ```

   Also ensure the password inside `WOODPECKER_DATABASE_DATASOURCE` matches. Follow the verified backup and rollback workflow in [agent guidance](../../AGENTS.md#live-configuration-and-updates); do not delete persistent volumes as routine recovery.

5. **Access**
   - Woodpecker server listens on port `8000` (HTTP API/UI) and `9000` (gRPC) inside the container by default.
   - Put it behind Caddy on the `ingress-admin` network, e.g.:
     - `https://ci.yourdomain.com` → `woodpecker-server:8000`

## Configuration

| Item        | Details                                                                              |
| ----------- | ------------------------------------------------------------------------------------ |
| **Access**  | Via Caddy (reverse-proxy to `woodpecker-server:8000`)                                |
| **Network** | `ingress-admin` for Caddy + default internal network for Postgres          |
| **Images**  | `woodpeckerci/woodpecker-server:v3.21.0`, `woodpeckerci/woodpecker-agent:v3.21.0`, `postgres:18.7-alpine`, pinned by digest |
| **Storage** | `woodpecker_pg18_data` (DB); agent identities live in the libvirt guests           |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `woodpecker-ci.yourdomain.com` or `ci.yourdomain.com` → `woodpecker-server:8000` |

## Gitea integration

- In Gitea:
  - Create an OAuth2 application with redirect URL pointing at the Woodpecker server URL (see Woodpecker docs for exact path).
  - Copy the client ID/secret into `WOODPECKER_GITEA_CLIENT` / `WOODPECKER_GITEA_SECRET`.
- In Woodpecker:
  - Access the UI at `https://ci.yourdomain.com`, sign in via Gitea, and enable repositories for builds.

The server stack starts without a local agent. Use the
[VM agent example](agent-vm/README.md) to run the agents and their workflow
networks inside their guests. CI runs only in those libvirt guests: there is no host
agent, and nothing runs builds through the server host's Docker socket.

## Agent identity and backups

Each guest keeps its agent's server-assigned ID in its own
`/etc/woodpecker/agent.conf`. Losing this state can register a replacement agent
and leave an offline record. Never share or clone agent identities: an agent
running elsewhere under a guest's ID makes the on-demand controller treat that
guest as busy and leave it shut off while work waits.

Back up the server database and configuration before an update. After
recreating a guest, confirm that its agent reconnects under the same ID and
executes a build. Container health alone is insufficient.

For an existing installation without a persistent mount, preserve and verify its
current `/etc/woodpecker/agent.conf` before recreating the agent, and seed its own
state volume before the new mount hides the container's existing file. Follow the
[backup and restore workflow](../../AGENTS.md#live-configuration-and-updates).
If an existing override already mounts agent state at `/etc/woodpecker`, retain
that volume: Compose merges volume entries by their container target. Do not
replace it with an empty volume or copy a different agent's file.

## Shared-host resource policy

Compose enforces one workflow at a time on this agent. Each build container,
including service containers, is limited to 2 CPUs, 6 GiB RAM, no swap, CPU
shares 128, and 64 MiB shared memory. The agent itself has a separate 1-CPU,
512-MiB RAM, no-swap, 256-process budget. Its limits do not contain the build
containers, which are siblings created through the host Docker socket.

These non-secret settings are explicit in Compose and override duplicate keys
in `stack.env`. Review this policy before raising limits. The server defaults
new repositories to a 30-minute pipeline timeout and allows at most 60 minutes
in repository settings. Check existing repositories' timeout settings separately.

Keep steps sequential on this shared host and limit service containers: the
6-GiB budget applies per container, not per workflow. Additional agents multiply
concurrency. Privileged jobs or jobs given the host Docker socket can launch
other workloads outside these limits and should use a separate build host.
Browser and large shell-analysis workloads can exhaust a 4-GiB ceiling without
an OOM kill. Size the host for the aggregate workload; compare cgroup memory
usage and limit events when commands stop responding. Local reproduction must
match both Docker limits: `--memory=6g --memory-swap=6g` keeps swap disabled.
Omitting the swap limit can let a local run pass using memory unavailable in CI.

CPU and memory limits do not bound disk usage or disk I/O. Monitor free space,
image/build-cache growth, and host I/O pressure. Do not automatically prune
shared images or volumes used by other stacks.

Before draining an agent for a slice change, inspect the unit's source, drop-ins,
resource properties and actual cgroup. A slice can be loaded implicitly with
pristine defaults. Loaded state alone does not establish custom configuration
or the intended resource policy.

Before changing an agent's build limits, disable scheduling on that agent and
wait until its active workflows reach zero. Recreate only the agent using the
locally installed image, then confirm its original identity reconnects before
reenabling scheduling. Other agents can continue processing the queue.

```bash
docker compose up -d --no-deps --pull never agent
```

A server timeout-policy change separately requires recreating the server.

Verify the next build container's Docker `HostConfig` resource fields. An
agent health check alone does not prove the build limits are applied. See the
[agent configuration](https://woodpecker-ci.org/docs/administration/configuration/agent)
and [Docker backend configuration](https://woodpecker-ci.org/docs/administration/configuration/backends/docker).

Resolve the CI build process's host PID to its leaf cgroup and check its kernel
limits and relevant ancestors separately from the agent budget. For image builds,
inspect the actual RUN worker. On cgroup v2, `memory.swap.max` exists on
[non-root cgroups](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files).
Stop the walk before the unified root. Missing files on other required cgroups
remain a failed check.

For Docker's systemd driver, the runtime parent is a slice unit name.
With [BuildKit 0.34.2](https://github.com/moby/buildkit/blob/v0.34.2/executor/oci/spec.go#L84-L95), as shipped in Moby 29.9.3, pass the full
hierarchy path to `--cgroup-parent`. For `woodpecker-ci.slice`, that is
`/woodpecker.slice/woodpecker-ci.slice`. These Docker and BuildKit CLI flags
do not configure the stock Woodpecker agent.

## Privileged plugins

Woodpecker 3 runs no plugin privileged by default; a pipeline that uses one
of the formerly privileged plugins without it fails to lint as a whole, even
when that step wouldn't run. Compose sets `WOODPECKER_PLUGINS_PRIVILEGED` to
the [Docker Buildx plugin](https://woodpecker-ci.org/plugins/docker-buildx)
under both of its names (`woodpeckerci/plugin-docker-buildx` and
`codeberg.org/woodpecker-plugins/docker-buildx`), so repositories can build
and publish images. Untagged entries match any tag or digest; a tagged entry
must match exactly. Drone's `plugins/docker`, `plugins/gcr` and `plugins/ecr`
stay off.

A plugin step can't run its own commands, but the plugin runs a privileged
Docker daemon and the Dockerfile builds inside it. The setting is
server-wide: every agent may receive such a step. Keep those agents in
dedicated VMs ([agent VMs](agent-vm/README.md)) and don't run an agent that
holds the host Docker socket alongside it.

## Optional trusted publisher broker

The [publisher broker contract](publisher-broker/README.md) defines a separately
selected `docker-compose.publisher-broker.yml` override for native GitHub
publication. It authenticates exact Woodpecker 3.21.0 extension signatures and
returns short-lived, source-bound publication leases for the four configured
repositories. Publisher helpers redeem them immediately before use through the
existing HTTPS ingress; queueing does not consume the GitHub token lifetime.
No App key enters a build, no host port/socket is added, and the default stack
continues without the broker. Keep netrc transfer and local fallback publisher
secrets disabled. Preparation requires explicit opt-in and never deploys it.

### Publisher broker files

The publisher broker reads three credential files from its private state
directory (`~/.local/state/woodpecker-publisher-broker/private`): `ghcr-token`,
`github-app.pem` and `woodpecker-public.pem`. Their source of truth is the
`prod:/publisher-broker` folder of the `woodpecker-ci` Infisical project, as
`GHCR_TOKEN`, `GITHUB_APP_PRIVATE_KEY` and `WOODPECKER_PUBLIC_KEY`. The folder
also holds `GHCR_USERNAME` and `GITHUB_APP_ID`, which stay in the broker's
`config.json` and are only cross-checked. The folder keeps these keys out of the
stack's `prod:/` root keys. Publication leases are minted per run by the broker
and have no stored value.

```sh
python3 stage-broker-files.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --profile OPERATOR_PROFILE --output secrets/broker.new \
  --compare ~/.local/state/woodpecker-publisher-broker/private
```

The helper creates a new owner-only directory with mode-0600 files, refuses
`REPLACE_ME` placeholders, unknown keys and overwrites, and reports only whether
each file and setting is `same`, `differs` or `missing`. To rotate a credential,
update Infisical, stage, then replace the differing files in the private
directory and recreate only `publisher-broker` under an authorized deployment.

## Optional CI-only no-swap ancestor

The [patched-agent contract](patches/README.md#ci-only-cgroup-parent) adds an administrator-only
Docker cgroup parent while preserving the existing workflow-network creation fix.
The optional `docker-compose.cgroup-parent.yml.example` and host slice are
inactive by default. They do not
change the official agent image, ingress, application data or per-container budgets.
Preparation never installs the host unit or selects this override.

Docker's configured equal RAM/swap limits must also be checked against the kernel.
Some runc/systemd combinations can lose a child's zero swap ceiling on a manager
reload. A CI-only ancestor with `MemorySwapMax=0` keeps the effective swap ceiling
zero even if a descendant's own ceiling becomes unlimited. Verify the actual
ancestor chain. Docker `HostConfig` alone is insufficient evidence.

## Optional Infisical delivery

Use a dedicated Infisical project at `prod:/` containing the unchanged
`POSTGRES_PASSWORD`, complete `WOODPECKER_DATABASE_DATASOURCE`,
`WOODPECKER_GITEA_SECRET` and `WOODPECKER_AGENT_SECRET`. The optional
`WOODPECKER_SECRET_EXTENSION_NETRC` value is a nonsecret boolean forwarding flag.
If it is already managed with these settings, preserve its existing `true` or
`false` value. It is not a netrc credential or token. Do not extract pipeline
secrets from the application database or rotate OAuth credentials as part of
this environment migration.

```bash
mkdir -m 700 secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --profile OPERATOR_PROFILE --output secrets/infisical.env.new
```

The helper creates a new mode-0600 Compose interpolation cache in an owner-only
directory and refuses overwrites. Verify the staged values privately, then move
the candidate to `infisical.env`. Remove the migrated assignments, including any
obsolete `WOODPECKER_DB_PASSWORD` alias, from `stack.env` and `.env`. The optional
override supplies that alias from the unchanged database password.

```bash
docker compose --env-file infisical.env --env-file stack.env \
  -f docker-compose.yml -f docker-compose.infisical.yml config --quiet
```

Use those same inputs for every authorized deployment. Preserve existing local
overrides, publisher configuration and agent resource limits. Remote agents need
only their unchanged agent secret in a private local cache, with their own
persistent agent configuration preserved. They do not need database or OAuth
credentials. Local caches permit restart without Infisical. Keep caches out of
Git and never put an operator Infisical token in application containers.

## Patched images and libvirt runners

This deployment can run upstream Woodpecker with the local fixes in
[`patches/`](patches/): an accepted `network_mode` schema entry for the server,
and Docker backend workflow-network creation plus an optional
`WOODPECKER_BACKEND_DOCKER_CGROUP_PARENT` for agents. A private
`docker-compose.override.yml` selects the resulting `localhost/` images. Agents
may also run in libvirt guests, each as a `woodpecker-agent.service` unit that
pins its image ID. The [`upgrade/`](upgrade/) tools repeat that whole update
for a new release.

[`patches/README.md`](patches/README.md) describes each patch and the
cgroup parent's host-slice and qualification requirements.
`runner` manages guests whose agent runs as a systemd unit. A guest started
from the [VM agent Compose example](agent-vm/README.md) is updated through that
Compose project instead.

| Tool | Runs as | Does |
| --- | --- | --- |
| `woodpecker_upgrade.py prepare` | operator | Ports the patches onto `v<version>`, runs the affected Go tests and builds static binaries. The server build includes the release archive's web UI. Base images are pinned by digest, and image contexts are written with a `receipt.json`. |
| `host.sh images\|backup\|upgrade\|unpause` | root on the server host | Builds and verifies the images, takes a Restic recovery point and test-restores it, then pauses agents, drains and switches images. |
| `woodpecker_upgrade.py runner` | libvirt user | Stages, switches, rolls back or reports the agent in a runner guest through the QEMU guest agent. |

`host.sh` reads compose files, env files and containers from the running
stack's labels, so it reuses the deployment's own override and secret caches.
Keep the operation directory private (for example under
`~/.local/state/`) and outside this repository.

```sh
cd stacks/woodpecker-ci/upgrade
W=~/.local/state/woodpecker-upgrade-3.22.0

# 1. Build. A Go toolchain satisfying upstream go.mod must be on PATH.
./woodpecker_upgrade.py prepare --version 3.22.0 --workdir "$W"

# 2. Preflight, images and verified recovery point (root, server host).
sudo ./host.sh check
sudo ./host.sh images "$W"
sudo ./host.sh backup "$W"

# 3. Stage agent images in every runner guest while CI keeps running.
./woodpecker_upgrade.py runner stage --domain RUNNER_DOMAIN --workdir "$W"
./woodpecker_upgrade.py runner stage --domain RUNNER_DOMAIN --workdir "$W" \
  --uri qemu+ssh://RUNNER_HOST/system

# 4. Pause scheduling, drain, switch PostgreSQL/server/local agent.
sudo ./host.sh upgrade "$W"

# 5. Switch each runner (it stays idle while scheduling is paused), then resume.
./woodpecker_upgrade.py runner switch --domain RUNNER_DOMAIN --workdir "$W"
sudo ./host.sh unpause "$W"
```

`prepare` stops on a patch conflict and leaves the clone in `$W/src`. Resolve
it, finish with `git am --continue`, rerun `prepare`, and store the refreshed
series with `woodpecker_upgrade.py export-patches --version VERSION --src "$W/src"
--author "NAME <ID+NAME@users.noreply.github.com>"`. Drop a patch once upstream
includes it.

`host.sh check` reports any running service whose configuration differs from
the files by more than its image. Review real differences. Accept intended ones
with `WP_ACCEPT_DRIFT=service,...`. The drain ignores workflows still marked
`running` past `WP_STALE_HOURS` (default 6). These are stale records beyond
the maximum pipeline timeout. `upgrade` restores the override and scheduling
if it fails before the switch completes. A stopped local agent stays stopped.

Rollback: `runner rollback` restores a guest's previous unit and image. Copy
`$W/host/override.before` over the override, then recreate the server. New
releases can add database migrations, so return to an older server only with
the database restored from the recorded Restic snapshot in
`$W/host/backup.json`.
