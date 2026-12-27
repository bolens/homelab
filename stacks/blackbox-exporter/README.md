# Blackbox Exporter

Prometheus Blackbox Exporter for probing endpoints over HTTP, TCP, and other protocols. Use it with Prometheus and Alertmanager to create synthetic checks (e.g. "can I reach my tunnel hostname from inside the homelab?").

**Website:** https://prometheus.io/docs/blackbox_exporter/latest/
**Docs:** https://prometheus.io/docs/blackbox_exporter/configuration/
**Docker image:** https://hub.docker.com/r/prom/blackbox-exporter
**GitHub:** https://github.com/prometheus/blackbox_exporter

## Quick start

1. From this directory, copy `stack.env.example` → `stack.env` and adjust if needed.
2. Copy `blackbox.yml.example` to `~/.config/blackbox-exporter/blackbox.yml` (create the directory if needed). Edit that file to customize probe modules; defaults include `http_2xx` and `tcp_connect`. When deploying from Arcane, set `BLACKBOX_CONFIG_PATH` to the absolute path of that file.
3. Start the stack:

   ```bash
   docker compose up -d
   ```

4. Point Prometheus at the exporter (e.g. target `blackbox-exporter:9115` on the `telemetry` network) and use `module=` query params for probes.

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Access**  | Internal only; Prometheus scrapes `blackbox-exporter:9115` on `telemetry` |
| **Config**  | Copy `blackbox.yml.example` to `~/.config/blackbox-exporter/blackbox.yml`; override with `BLACKBOX_CONFIG_PATH` (e.g. in Arcane) |
| **Network** | Internal `telemetry` for scrapes and a stack-owned `probe-egress` bridge for outbound DNS and probes. No host ports are published. |
| **Env**     | See `stack.env.example` and `documents/ENV-VARS.md` for TZ/locale.     |

The exporter needs outbound access to probe public endpoints. Attaching it only
to an internal network causes DNS failures even while its health check and
Prometheus scrape succeed. Compose creates `probe-egress`; preparation creates
only the shared internal `telemetry` network. Existing deployments must apply
the updated Compose networking. Keep `telemetry` internal.

Check `probe_success`, rather than only `up`, to verify monitored endpoints.
`up` confirms Prometheus can scrape the exporter even when its probe fails.
The Caddy snippet is optional and requires explicitly attaching the exporter to
Caddy's ingress network. The default deployment exposes no browser route.

### Example Prometheus scrape config

Add a job to your `prometheus.yml` similar to:

```yaml
scrape_configs:
  - job_name: 'blackbox'
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://caddy.home
          - https://example.yourdomain.com
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

### Uptime checks

The `uptime_*` modules back the [Prometheus uptime checks](../prometheus/uptime/README.md)
that replace Uptime Kuma. Merge them into an existing `blackbox.yml`, run
`--config.check`, then reload the exporter. They cover no-redirect status
rules, login redirects and JSON health bodies.

`uptime_http_health_2xx` and `uptime_http_head_2xx` keep public probes small.
Every public uptime target needs HEAD or a `body_size_limit` of at most 16 KB,
as described in [Keep public probes light](../prometheus/uptime/README.md#keep-public-probes-light).

`docker-compose.uptime.yml` is an opt-in override that adds a second exporter,
`blackbox-uptime`, for those checks. It shares `blackbox.yml` with the main
exporter but differs in two ways:

- **Resolver.** It resolves names through public DNS (`BLACKBOX_UPTIME_DNS_1`
  and `BLACKBOX_UPTIME_DNS_2`, default Cloudflare). Public hostnames are then
  probed through the same edge path users take. A split-horizon LAN resolver
  would send them straight to the reverse proxy and hide edge failures, and a
  stopped backend can pass when the proxy answers for it. The main exporter
  keeps its resolver, so LAN-only names still work there.
- **Networks.** Some uptime targets are internal readiness endpoints with no
  public route. The uptime exporter joins `ingress-public`,
  `ingress-sensitive`, `ingress-admin` and `mail-clients` to reach them by
  container name. Each attachment lets it open connections to every container
  on that network. This is a security-relevant choice: attach only the
  networks your internal targets need, and keep its ports unpublished.

```bash
docker compose -f docker-compose.yml -f docker-compose.uptime.yml up -d
```

## Updating

The stack pins Blackbox Exporter 0.30.0 by digest. The
[0.29.1 release notes](https://github.com/prometheus/blackbox_exporter/releases/tag/v0.29.1)
include CA trust and HTTP/TLS security fixes.
[0.30.0](https://github.com/prometheus/blackbox_exporter/releases/tag/v0.30.0) stops
decoding target URLs twice, so escapes such as `%2F` are kept as written. Preserve TLS verification when
checking probe changes. Validate the entire existing configuration with
`--config.check` before replacing the service, then compare `probe_success` for
representative modules and targets. An exporter scrape returning HTTP 200 does
not prove its probes succeeded.

Keep `NET_RAW` for ICMP, the egress bridge for external DNS/HTTP probes, and the
error-only service and prober logging flags. This example has no application
secret. If local modules use authentication or private TLS keys, manage those
values separately and keep runtime configuration out of Git.
