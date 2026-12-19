# Prometheus

Metrics collection and storage. Scrapes cAdvisor (container metrics) and itself. Grafana uses Prometheus as a datasource for dashboards.

**Website:** https://prometheus.io
**Docs:** https://prometheus.io/docs/introduction/overview/
**GitHub:** https://github.com/prometheus/prometheus
**Docker image:** https://hub.docker.com/r/prom/prometheus
**Releases:** https://github.com/prometheus/prometheus/releases

## Quick start

1. **Config file:** Copy `prometheus.yml.example` to `~/.config/prometheus/prometheus.yml` (create the directory if needed). The example includes scrape jobs (self, cAdvisor, node-exporter), an `alerting` block to `alertmanager:9093`, and `rule_files` pointing at `alerts.yml`. The stack mounts the file read-only.
2. **Alert rules:** Create `~/.config/prometheus/rules` and copy `alerts.yml.example` to `~/.config/prometheus/rules/alerts.yml`. The example rules include InstanceDown, NodeMemoryHigh, NodeDiskSpaceLow, ProbeDown (Blackbox), and PrometheusConfigReloadFailure. If you use a different path, set `PROMETHEUS_RULES_PATH` in `stack.env` to that directory.
3. Deploy **cAdvisor** first (so Prometheus has a target to scrape). For the full order (network → Caddy → Prometheus → cAdvisor → Grafana), see the main [docker README](../../README.md) section **Step-by-step: Grafana & Prometheus integration**.
4. Start: `docker compose up -d` from this directory (or deploy it as an Arcane project).
5. Open via Caddy (e.g. https://prometheus.yourdomain.com) to run PromQL queries, check targets (Status → Targets), or view firing alerts (Alerts).

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `prometheus:9090`) |
| **Config** | `~/.config/prometheus/prometheus.yml` (copy from `prometheus.yml.example`; edit on the host) |
| **Volume** | `prometheus_data` (time-series data); retention default **30d** (set `PROMETHEUS_RETENTION_TIME` in `stack.env` to override, e.g. `15d`, `90d`) |
| **Network** | `telemetry`, shared with Caddy, Grafana, cAdvisor |

**Config path override:** Set `PROMETHEUS_CONFIG_PATH` (e.g. in `stack.env` or Arcane's project environment) to an absolute path if you use a different location (e.g. `/opt/prometheus/prometheus.yml`).

**Rules path override:** Set `PROMETHEUS_RULES_PATH` to the absolute path of the directory containing `alerts.yml` (e.g. `/home/youruser/.config/prometheus/rules` or `/opt/prometheus/rules`). Required when deploying from Arcane so the rules directory is mounted correctly.

### Using this stack in Arcane

**You must set `PROMETHEUS_CONFIG_PATH` when deploying from Arcane.** Arcane does not expand your host `$HOME`, so the default path does not point at your config file; the stack will then fail with a mount error ("mount a directory onto a file"). Set the variable to the **absolute path** of your config file on the host.

1. **Put the config file on the host** where Docker (and Arcane) run, e.g.:
   - `~/.config/prometheus/prometheus.yml` → absolute path: `/home/youruser/.config/prometheus/prometheus.yml` (replace `youruser` with your homelab-user)
   - or `/opt/prometheus/prometheus.yml` (create the directory, copy `prometheus.yml.example` to `prometheus.yml` there).
2. **Create an Arcane project** (paste the compose, or deploy from Git).
3. **Add an environment variable** (required for Arcane):
   - Name: `PROMETHEUS_CONFIG_PATH`
   - Value: the **exact absolute path** to the `prometheus.yml` file on the host (e.g. `/home/youruser/.config/prometheus/prometheus.yml` or `/opt/prometheus/prometheus.yml`).
4. Deploy the stack. Prometheus will read the config from that path.

**Adding targets:** Edit your config file and add a `scrape_configs` entry. Reload without restart: `curl -X POST http://prometheus:9090/-/reload` (or from host via Caddy, or restart the stack).

For an Access-protected Paperclip deployment, the optional
`blackbox_paperclip_origin` example checks the existing private Caddy route.
Set `hostname` to the Paperclip virtual host and point the target URL at an
operator-approved Caddy listener already reachable by Blackbox Exporter. The
[`paperclip_origin_health` module](../blackbox-exporter/blackbox.yml.example)
requires HTTP 200 and the application's `status: ok` response. It leaves
redirects unfollowed. Verify `probe_success` and `probe_http_status_code` for
the new job. This check covers the origin route. Public Access authentication
has its own verification path.


For optional IPTV health checks, copy
`../dispatcharr/maintenance/alerts.yml` into the mounted rules directory under
a distinct filename and add that container path to `rule_files`. The metrics
arrive through Node Exporter's opt-in textfile collector, so no new scrape
target or external listener is required. Validate rules and config with
`promtool` before reloading. Existing alert routes and receivers still apply.

## Uptime checks

The [uptime directory](uptime/README.md) replaces Uptime Kuma with tracked
Blackbox targets, container-health and heartbeat rules, and Alertmanager routes.
Preparation copies its target and rule examples into the rules directory when
they are absent. Adding the scrape jobs and rule file stays a reviewed edit.

## Start

`docker compose up -d` from this directory.

### Optional Unbound statistics

Merge `../unbound/prometheus-scrape.yml.example` into `scrape_configs` with your
private exporter targets. Use the job name `unbound` and `resolver` labels
`primary` and `secondary` for the supplied Grafana dashboard. Exporters use mTLS
control locally. Prometheus scrapes aggregate metrics over the private monitoring
interface and needs no resolver private keys. Validate the complete candidate
configuration with `promtool check config` before reload.

## Producer-owned Infisical credentials

Prometheus's scrape credentials belong to the service issuing them. For example,
keep `GITEA_METRICS_TOKEN` in Gitea's Infisical project rather than duplicating it
in a Prometheus project. Keep its existing `authorization.credentials_file` path.
Prometheus has no required application password or environment secret of its own.
Use private local file delivery so ordinary restarts do not depend on Infisical.

Stage a candidate privately with an authenticated CLI:

```bash
install -d -m 700 /private/prometheus-secrets
python3 stage-infisical-token.py --domain https://secrets.example.com \
  --project-id PRODUCER_PROJECT_ID --key GITEA_METRICS_TOKEN \
  --output /private/prometheus-secrets/token.candidate
```

Compare it with the existing consumer before adoption. Retain an owner-only cache
and install the consumer mode 0600, owned by Prometheus's actual container UID,
normally 65534. The host directory must permit that account to traverse it. The
helper can check exact equality without changing either file:

```bash
python3 stage-infisical-token.py --check-cache /private/prometheus-secrets/token.candidate \
  --consumer /private/prometheus-rules/gitea_metrics_token
```

Run that check with suitable read access before lifecycle changes. It refuses
nonprivate files, symlinks and stale credentials. Update the producer, canonical
Infisical value, local cache and all consuming files together during rotation.
No scrape credentials should be written into Compose or committed YAML.

### Optional LiteLLM metrics

Create an internal Docker network named `litellm-metrics`. Include
`docker-compose.litellm.yml` with the existing Prometheus Compose files and
`../litellm/docker-compose.metrics.yml` with the LiteLLM files. Stage
`LITELLM_PROMETHEUS_API_KEY` from the LiteLLM Infisical project as
`/etc/prometheus/rules/litellm_metrics_token` using the private file delivery
above. Append `litellm-scrape.yml.example` to `scrape_configs`, run
`promtool check config`, and reload. Check `up{job="litellm"}` and real
request counters. This scrape collects gateway traffic metrics; the
`uptime_http` liveness check runs separately.

Use the complete owning Compose file set, including private overrides. Record
existing network attachments before recreation and confirm the rendered model
preserves them. The portable base example alone does not describe manual runtime
attachments.

For image updates, stop Prometheus and back up the complete TSDB, including WAL,
configuration, rules and credential consumers. Verify restored block readability
and start the candidate against a disposable working copy without production
network access or published ports. Compare historical query results at a fixed
baseline timestamp, then verify current targets and newly ingested samples after
rollout. Preserve matching configuration and state with the prior image until
acceptance passes. Never delete retained metrics to simplify an update.

## Arcane management monitoring

The public probe inventory checks Arcane's HTTPS interface and `/api/health`. The critical alert selectors include the same hostname and health path. Retire former Portainer targets in the live scrape configuration and rule selectors together, validate with `promtool`, then reload Prometheus. Verify `probe_success == 1` for both Arcane targets. Exporter scrape health alone does not prove the application probe. The [Arcane stack](../arcane/README.md) also describes local container and remote agent checks.
