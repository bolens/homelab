# Monitoring and observability

[Documentation](README.md)

This guide explains how the repository's monitoring stacks fit together. Each
component remains optional and independently deployable. Read the linked stack
README before configuring or starting it.

## Pick the capabilities you need

| Capability | Primary stacks | Purpose |
|---|---|---|
| Dashboards | [Grafana](../stacks/grafana/README.md) | Visualize metrics and logs |
| Metrics storage | [Prometheus](../stacks/prometheus/README.md) | Scrape and query time-series metrics |
| Container metrics | [cAdvisor](../stacks/cadvisor/README.md) | Export container CPU, memory, network, and filesystem metrics |
| Host metrics | [Node Exporter](../stacks/node-exporter/README.md) | Export host operating-system metrics |
| Synthetic probes | [Blackbox Exporter](../stacks/blackbox-exporter/README.md) | Probe HTTP, TCP, DNS, and ICMP targets |
| Alert routing | [Alertmanager](../stacks/alertmanager/README.md) | Group and route Prometheus alerts |
| Notifications | [Gotify](../stacks/gotify/README.md) | Deliver push notifications, including Alertmanager webhooks |
| Log storage | [Loki](../stacks/loki/README.md) | Store and query logs |
| Container log shipping | [Grafana Alloy](../stacks/grafana-alloy/README.md) | Discover Docker containers and send their logs to Loki |
| Host log shipping | [Grafana Alloy](../stacks/grafana-alloy/README.md) | Send host files and journald logs to Loki |
| Availability monitoring | [Prometheus uptime checks](../stacks/prometheus/uptime/README.md) | Tracked HTTP, TCP, container and heartbeat checks routed through Alertmanager |
| Disk health | [Scrutiny](../stacks/scrutiny/README.md) | Monitor SMART data for physical disks |

Do not run multiple agents against the same log source unless duplicate events
are intentional. In the repository's baseline, Alloy handles Docker container
logs, host files and journald. Promtail and Vector are [retired](RETIRED-STACKS.md).

## Shared networks

Monitoring traffic uses the internal `telemetry` network. Browser-facing
administration UIs normally use `ingress-admin` so Caddy can proxy them without
publishing their application ports directly.

Create these networks once if the selected stack READMEs require them:

```bash
docker network create --internal telemetry
docker network create ingress-admin
```

The internal flag prevents direct external access to `telemetry`. Caddy should
join `ingress-admin`, not `telemetry`.

Blackbox Exporter also uses its own outbound `probe-egress` bridge for public
DNS and endpoint probes. It publishes no host ports. An exporter attached only
to internal `telemetry` can pass its scrape and health checks while every public
probe fails. Check `probe_success` as well as `up`.

## Recommended deployment order

1. Deploy [Caddy](../stacks/caddy/README.md) if dashboards will be accessed by
   hostname.
2. Deploy [Prometheus](../stacks/prometheus/README.md) for metrics storage.
3. Add metric exporters such as
   [cAdvisor](../stacks/cadvisor/README.md),
   [Node Exporter](../stacks/node-exporter/README.md), or
   [Blackbox Exporter](../stacks/blackbox-exporter/README.md).
4. Deploy [Grafana](../stacks/grafana/README.md) and install its example
   provisioning files.
5. Optionally add [Alertmanager](../stacks/alertmanager/README.md) and a
   notification receiver such as [Gotify](../stacks/gotify/README.md).
6. For centralized logs, deploy [Loki](../stacks/loki/README.md), followed by
   the selected log shipper or shippers.
7. Add the [uptime checks](../stacks/prometheus/uptime/README.md) for active
   endpoint, container and scheduled-job checks.

This is dependency order, not a requirement to install the entire suite.

## Metrics flow

```text
cAdvisor ───────┐
Node Exporter ──┼──> Prometheus ──> Grafana
Blackbox ───────┘         │
                          └──> Alertmanager ──> Gotify adapter ──> Gotify or another receiver
```

Prometheus must share `telemetry` with the exporters it scrapes. Grafana also
uses `telemetry` to query Prometheus, while its web UI is reached through
`ingress-admin`.

The Prometheus example configuration includes the repository's baseline scrape
and alerting structure. Follow the Prometheus README when copying it because
its host path may need to be supplied explicitly for Arcane deployments.

## Logging flow

```text
Docker containers ──> Alloy ─────┐
                                  ├──> Loki ──> Grafana
Host files/journald ─> Alloy ─────┘
```

Install Loki before its shippers, then verify Loki readiness before debugging a
shipper. Grafana's example datasource provisioning includes Loki. See
[Logging hardening](LOGGING-HARDENING.md) for Docker log rotation, Alloy
permissions, and Loki migration notes.

## Health and availability checks

Use a service's documented health or readiness endpoint when it has one.
Otherwise, use an HTTP check against its normal application URL or an
appropriate TCP check. The stack README is the source of truth because paths
and ports can change with application versions.

Common monitoring endpoints include:

| Stack | Endpoint |
|---|---|
| [Alertmanager](../stacks/alertmanager/README.md) | `/-/healthy` |
| [cAdvisor](../stacks/cadvisor/README.md) | `/healthz` |
| [Grafana](../stacks/grafana/README.md) | `/api/health` |
| [Loki](../stacks/loki/README.md) | `/ready` on internal port `3100` |
| [n8n](../stacks/n8n/README.md) | `/healthz` |
| [Prometheus](../stacks/prometheus/README.md) | `/-/healthy` |
| [Alloy host inputs](../stacks/grafana-alloy/README.md#host-files-and-journal-migration) | File and journal metrics on internal port `12345` |
| [Umami](../stacks/umami/README.md) | `/api/heartbeat` |
| [Vaultwarden](../stacks/vaultwarden/README.md) | `/alive` |

When monitoring through Caddy, check the public or private application hostname
to exercise DNS, TLS, proxying, and the backend together. An internal endpoint
check is still useful for distinguishing an ingress failure from an application
failure.

### Public and private probe paths

Split DNS resolves `*.bolens.dev` to the private gateway on the LAN and the
VPN. Each prober must use the path it is meant to test:

- **Uptime Kuma checks public uptime.** It runs with public resolvers
  (`1.1.1.1`, `1.0.0.1`) in a private Compose override, so its `bolens.dev`
  monitors cross Cloudflare and the tunnel. Container-name monitors still use
  Docker's embedded DNS.
- **Blackbox Exporter and Prometheus stay on the LAN.** Blackbox resolves
  through the host to the private gateway, and Prometheus scrapes by container
  name. Neither should be given public resolvers.

The two paths guard different hosts. On the private path every app sits behind
the [Authentik guard](NETBIRD-SPLIT-DNS-ROLLOUT.md#retiring-cloudflare-access-behind-the-guard).
On the public path only some do, and others answer directly or redirect to
their own login page. Classify each monitor by the path its prober uses. Never
reuse a classification made from the other path.

A monitor on a guarded host must not follow redirects. Otherwise it reaches the
Authentik login page and reports "up" whatever the backend state; this hid a
stopped container for a day. Use an edge check instead:

- Kuma: maximum redirects `0`, accepted status `302`.
- Blackbox: the `http_edge_auth` module (no redirects, status `302`, `Location`
  must point at Authentik or an outpost path). Route a target to it with the
  `probe_module` target label.

An edge check proves only that DNS, TLS, ingress and the guard work. Pair it
with an internal readiness check on the container name to cover the app itself.

## Validation and smoke checks

The repository includes targeted helpers:

```bash
./scripts/validate-monitoring-config.sh
./scripts/monitoring-smoke-check.sh
```

The validation helper checks configuration syntax and relationships. The smoke
check queries running services, so use it only after the relevant monitoring
stacks are deployed. See the [scripts reference](../scripts/README.md) for
details.

For container failures and restart behavior, continue with
[Troubleshooting](TROUBLESHOOTING.md).

Reader monitoring should pair container checks with internal HTTP checks for Ladder, Marreta, Readeck and Wallabag. Keep Authentik and edge authentication checks separate, since an authentication redirect does not prove reader health. Add the targets to the tracked uptime target file and the container list, then reload Prometheus. The browser sidecar needs CDP discovery plus periodic real navigation validation.
