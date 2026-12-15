# cAdvisor

Container resource metrics (CPU, memory, network, filesystem) for all containers on the host. Prometheus scrapes cAdvisor; Grafana displays the data (e.g. dashboard 893).

**Website:** https://github.com/google/cadvisor
**Docs:** https://github.com/google/cadvisor/tree/master/docs
**GitHub:** https://github.com/google/cadvisor
**Docker image:** https://ghcr.io/google/cadvisor
**Releases:** https://github.com/google/cadvisor/releases

## Quick start

1. Start: `docker compose up -d` from this directory (or deploy as stack in Portainer).
2. Deploy **Prometheus** next (scrapes cAdvisor); then **Grafana** for dashboards.
3. Optional: open via Caddy (e.g. https://cadvisor.home) to see cAdvisor's built-in UI.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `cadvisor:8080`) |
| **Network** | `ingress-admin`, shared with Caddy, Prometheus, Grafana |
| **Privileged** | Required for full container and host visibility |

**Portainer:** Deploy as usual; no config files or volumes. The container runs privileged; ensure you're comfortable with that on the host.

To limit Prometheus scrape size on hosts with many containers, cAdvisor exports
only the `com.docker.compose.project` and `com.docker.compose.service` Docker
labels. Container resource metrics, names, images, and the Compose labels used
by the repository's dashboards and alerts remain available. Add another label
to `-whitelisted_container_labels` only when a query explicitly depends on it;
each exported label is repeated across many time series.

## Start

`docker compose up -d` from this directory.

## Troubleshooting

- **Container exited with code 137**, Exit 137 usually means the process was killed (SIGKILL), often by the OOM killer or a manual stop. The stack sets a 512M memory limit to reduce OOM risk. Restart with `docker compose up -d`. If it keeps exiting, increase the limit in `docker-compose.yml` (`deploy.resources.limits.memory`) or ensure the host has enough free RAM. You may see warnings in logs about some cgroup paths (e.g. net_cls, waydroid); cAdvisor continues and still reports Docker container stats.
- **cgroup v2 hosts**, On systems with cgroup v2 (e.g. Ubuntu 22.04+, kernel 5.15+), cAdvisor can log "invalid cross-device link" or similar for some paths; it often still reports container stats. If the container exits repeatedly, check logs and consider running a newer cAdvisor image when available with full cgroup v2 support.


## Updating

The stack pins cAdvisor 0.61.1 from `ghcr.io/google/cadvisor` by digest. Upstream
moved images to GHCR starting with 0.53.0. Keep the existing mount, privilege,
network and Docker label allowlist settings when updating. Verify actual
container CPU and memory series after discovery completes, rather than relying
on the health endpoint alone. No application credential is required by this
example. Keep any local authentication or storage-plugin credentials in your
secret manager and out of environment examples.

Since 0.57.0, `container_start_time_seconds` reports runtime start time and the
previous creation-time value is exported as `container_creation_time_seconds`.
Review queries that depended on the old meaning. Newer releases also add cgroup
v2 memory metrics. See the [0.57.0 release notes](https://github.com/google/cadvisor/releases/tag/v0.57.0)
and [0.61.1 release notes](https://github.com/google/cadvisor/releases/tag/v0.61.1).
Upstream image tags are `v`-prefixed from 0.61.

cAdvisor keeps its recent samples in memory. Prometheus owns the durable metric
history. The host root, runtime and sysfs mounts are observation inputs, not
exporter-owned application data. Back up deployment configuration before
updating and verify recovery with read-only inputs and no published drill ports.
