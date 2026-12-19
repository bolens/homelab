# Node Exporter

Prometheus Node Exporter for host-level metrics (CPU, memory, disk, network). Use with Prometheus and Grafana (e.g. dashboard **1860** – Node Exporter Full).

**Website:** https://prometheus.io/docs/guides/node-exporter/
**Docs:** https://prometheus.io/docs/guides/node-exporter/
**Docker image:** https://hub.docker.com/r/prom/node-exporter
**GitHub:** https://github.com/prometheus/node_exporter

## Quick start

1. Copy `stack.env.example` → `stack.env` (optional; used for TZ/locale if you add env_file).
2. Start the stack:

   ```bash
   docker compose up -d
   ```

3. Add a scrape job in your Prometheus config (`~/.config/prometheus/prometheus.yml`):

   ```yaml
   scrape_configs:
     - job_name: node
       static_configs:
         - targets: ["node-exporter:9100"]
   ```

4. Reload Prometheus, then in Grafana import dashboard **1860** (Node Exporter Full).

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Access**  | Internal only; Prometheus scrapes `node-exporter:9100` on `telemetry`    |
| **Network** | `telemetry`, shared with Prometheus, Grafana, cAdvisor                 |
| **Host data** | Mounts host root (`/:/host:ro,rslave`) so metrics reflect the Docker host |

The container health check uses the lightweight `/` landing page. Prometheus
continues scraping `/metrics`; using `/metrics` for health would redundantly run
every enabled collector once per health interval.

## Start

`docker compose up -d` from this directory.

## Host-generated metrics

The opt-in `docker-compose.textfile.yml` enables the textfile collector at
`/host/var/lib/node_exporter/textfile_collector`, using the existing read-only
host-root mount. Set `NODE_EXPORTER_TEXTFILE_DIRECTORY` for another host path.
It adds no mount, privilege or published port. Combine it explicitly with the
base file and any existing override when deploying. Preparation does not
enable the collector or start metric-producing jobs.

Host jobs should write aggregate numeric metrics to a temporary file, set
read permissions and atomically rename it to a `.prom` file. Include the last
successful update timestamp so Prometheus can detect a stopped job rather than
silently retaining old values. Do not put credentials, personal identifiers,
program titles or stream URLs in metric labels. The optional Dispatcharr
maintenance helper supplies one such metrics file and alert rules.


### Container health

`container-health/container-health.sh` replaces Uptime Kuma's Docker monitors
and push reporters. Every minute it inspects the containers named in a list,
in one bounded `docker inspect` call. It writes `container_health.prom`:

- `homelab_container_up`: 1 when the container is running and either healthy
  or without a health check;
- `homelab_container_state_info`: its state and health;
- `homelab_container_report_timestamp_seconds`: when the report was written;
- optional `homelab_marker_present` values, one per `NAME=PATH` argument.

The writer needs Docker access, so run it as root from the host scheduler, not
in this container. Use `container-health.service.example` with
`container-health.timer`, or `container-health.cron.example` on hosts without
systemd timers. The generated `containers-*.list.example` files list the
containers each former Kuma host monitored. cAdvisor reports resource use but
not Docker health status, so it does not replace this writer. Alert rules are
in [the Prometheus uptime checks](../prometheus/uptime/README.md).

## Updating

The image is pinned to Node Exporter 1.13.1 by digest. If the running image already
has that digest, verify host metrics without restarting it. Preserve local
collector flags, textfile input paths and listen-address overrides when updating.
Check CPU, memory, filesystem, network and collector-success metrics after the
change. The [1.13.1 release notes](https://github.com/prometheus/node_exporter/releases/tag/v1.13.1)
describe the upstream fixes. 1.13 restores the earlier `node_cpu_frequency_hertz`
behaviour and deprecates `nvme_namespace_capacity_bytes`; check dashboards that use
them.

This example requires no application credentials. If local web authentication
is configured, keep its credential files private and manage their canonical
values in your secret manager. Node Exporter stores no application state. Host
files and generated textfile metrics remain read-only inputs and Prometheus owns
the durable history. Back up owning deployment configuration rather than copying
host roots as exporter data.
