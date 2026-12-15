# Loki – log aggregation

[Loki](https://grafana.com/oss/loki/) is a log aggregation system from Grafana, optimized for storing and querying logs with Prometheus-style labels. This stack runs a single-node Loki instance. Deploy **Grafana Alloy** (`stacks/grafana-alloy`) separately to ship host and container logs to Loki.

**Loki:** https://grafana.com/oss/loki/
**Docker image:** https://hub.docker.com/r/grafana/loki

## Quick start

1. **Config** (path must exist before deploy)

   From the `docker/` repo root:

   ```bash
   mkdir -p ~/.config/loki
   cp stacks/loki/loki-config.yml.example ~/.config/loki/loki-config.yml
   ```

   Edit if needed (storage paths, limits). When deploying from Portainer, set `LOKI_CONFIG_PATH` to the absolute path of this file.

2. Optionally copy `stack.env.example` → `stack.env` to set `TZ` or override the config path.

3. **Deploy**

   ```bash
   docker compose up -d
   ```

4. **Grafana** – Add Loki as a data source (e.g. `http://loki:3100`) or use provisioned datasources. Use **Explore** → **Loki** to query logs. Deploy `stacks/grafana-alloy` to ship logs into Loki.

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Loki HTTP API is internal on `telemetry`; typically not exposed via Caddy   |
| **Config**  | Copy `loki-config.yml.example` → `~/.config/loki/loki-config.yml`; override with `LOKI_CONFIG_PATH` (e.g. in Portainer) |
| **Network** | `telemetry` (so Grafana and Alloy can reach Loki)                         |
| **Storage** | `loki_data` volume (indexes, chunks, WAL)                                  |

## Notes

- This is a simple, single-node Loki suitable for homelab use. For HA or larger deployments, see the official Loki docs.
- By default, Loki stores data on local disk in the `loki_data` volume. The example config sets **retention** to **30 days** (`retention_period: 720h`) with the compactor enforcing deletion; adjust in `loki-config.yml` if needed. Ensure the host has enough disk space for your log retention needs.

## Retention errors after the schema transition

Loki 3.7.x, including 3.7.11, can report `failed to apply retention` with
`could not find entry of chunk ... to remove it` while compacting older
`boltdb-shipper` tables. Its deletion code still contains the strict cross-table
entry check described in [upstream issue #23358](https://github.com/grafana/loki/issues/23358).
This can block expiration even when ingestion, queries, and readiness work.
Check compactor retention success and disk growth separately from container
health. Keep both schema periods so historical logs remain queryable. Do not
delete indexes or chunks, disable retention, or downgrade across the schema
transition merely to clear this error. A patched image needs backup/restore proof
and verification of queries and retention before deployment.

## Image maintenance and credentials

The Compose image is pinned to the upstream Loki 3.7.11 release and registry
digest. Keep the existing schema periods and retention settings when updating.
This filesystem-storage example has no object-store credentials or application
password to import into Infisical. Keep access on the intended private telemetry
network and preserve the existing ingress policy. Authenticated storage backends
need their actual credentials inventoried separately, without displaying them.

Before changing the image, quiesce the producing collectors, stop Loki and back
up its full data volume and configuration, including chunks, indexes and WAL.
Restore to isolated copies and compare file hashes and metadata. Prove historical
queries with the compatible old image and the candidate before live deployment.
Preserve the prior image with its matching data/configuration until historical
queries, fresh collector log delivery and retention behavior are checked. Never
remove chunks or change schema/retention to simplify an image update.
