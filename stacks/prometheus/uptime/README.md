# Prometheus uptime checks

These files replace [Uptime Kuma](../../uptime-kuma/README.md) with tracked
Prometheus configuration. Checks, alert rules and routes live in Git rather than
in a UI-edited database. Alertmanager is the only alerting system.

| Former Kuma monitor | Replacement | Alert |
|---|---|---|
| HTTP, JSON query | `uptime_http` job through [Blackbox Exporter](../../blackbox-exporter/README.md) | `UptimeProbeFailed` |
| Port | `uptime_tcp` job, `tcp_connect` module | `UptimeProbeFailed` |
| Docker container | [container-health writer](../../node-exporter/container-health/) on each host, read by Node Exporter | `UptimeContainerDown`, `UptimeContainerReportStale` |
| grove push reporter | the same writer on grove; the NZBGet digest marker becomes `homelab_marker_present` | `UptimeContainerDown`, `NzbgetFailureDigestUndelivered` |
| Restic push | [`restic_backup.prom`](../../restic/README.md#run-heartbeat) | `ResticBackupFailed`, `ResticBackupStale` |
| Recyclarr push | [`recyclarr_preview.prom`](../../recyclarr/README.md#scheduled-previews) | `RecyclarrPreviewFailed`, `RecyclarrPreviewStale` |
| Maintenance window | Alertmanager `grove-daily-backup` time interval | muted, not dropped |
| Notifications | Alertmanager [uptime routes](../../alertmanager/README.md#uptime-routing) | Gotify plus failure-only email |

[PARITY.md](PARITY.md) maps every former monitor to its replacement.

Alert delays follow Kuma's timing. A probe or container must fail for one minute,
which matches a 60-second interval with two 30-second retries. The container
writer must report at least every three minutes. Restic must succeed within
26 hours and Recyclarr within 14 hours.

## Files

| File | Purpose |
|---|---|
| `uptime-scrape.yml.example` | `uptime_http` and `uptime_tcp` jobs to append to `scrape_configs` |
| `uptime-http-targets.yml.example`, `uptime-tcp-targets.yml.example` | `file_sd` targets, one per monitor with an `uptime_name` label; the domain is replaced by `example.com` |
| `uptime-alerts.yml.example` | Alert rules; `uptime-alerts.test.yml` holds their `promtool` tests |
| `check_probe_cost.py` | Refuses public probes that download whole pages |
| `status-pages.json`, `status_dashboards.py` | Public status pages and the generator for their Grafana dashboards |
| `kuma-export.sql`, `kuma_to_prometheus.py` | Read-only Kuma export and the one-time generator for the target, container and parity files |

## Install

1. Merge the `uptime_*` modules from
   [`blackbox.yml.example`](../../blackbox-exporter/blackbox.yml.example) into
   your Blackbox configuration, and reload it. Start the opt-in
   [uptime exporter](../../blackbox-exporter/README.md#uptime-checks): it
   resolves through public DNS, so checks follow the users' edge path, and it
   reaches internal readiness targets.
2. Copy both target files and `uptime-alerts.yml.example` into the Prometheus
   rules directory, which is already mounted at `/etc/prometheus/rules`. Drop
   the `.example` suffix. Add `/etc/prometheus/rules/uptime-alerts.yml` to
   `rule_files`.
3. Append both jobs from `uptime-scrape.yml.example` to `scrape_configs`. In
   your private copy, set the first relabel `replacement` to your real domain.
   Target files keep `example.com`, so the private domain never enters Git.
4. Install the container-health writer on each Docker host. Then
   [enable Node Exporter's textfile collector](../../node-exporter/README.md#host-generated-metrics).
   The writer runs every minute from a systemd timer, or from cron on hosts
   without systemd. Give it the host's expected container list.
5. Apply the [Alertmanager uptime routes](../../alertmanager/README.md#uptime-routing).
6. Validate before reloading:

   ```bash
   promtool check config prometheus.yml
   promtool test rules uptime-alerts.test.yml
   amtool check-config alertmanager.yml
   ```

Check `probe_success{job="uptime_http"}`, rather than `up`. The exporter
answers its scrape even when a probe fails.

## Keep public probes light

The uptime exporter uses public DNS, so each public probe goes from home to
Cloudflare and back. Its response is sent through the home connection's upload.
A 345 KB login page checked every minute costs about 500 MB a day.

Every public target must use a module that cannot download a whole page:

| Situation | Module | Target |
|---|---|---|
| The app has a health address | `uptime_http_health_2xx` | That address; a body over 16 KB fails |
| No health address, but the app answers HEAD | `uptime_http_head_2xx` | The final page, since redirects are not followed |
| The host is behind an edge login | `uptime_http_302_noredirect` | Any path; pair it with a container or internal check |
| The body proves health | `uptime_json_*` | The JSON health address |

Container names and private addresses never use the upload, so they have no
limit. `check_probe_cost.py` refuses other public targets. It runs in
`make validate` through its unit test and in `validate-monitoring-config.sh`.
Check a private copy before reloading:

```bash
python3 check_probe_cost.py --blackbox /path/to/blackbox.yml \
  --targets /path/to/uptime-http-targets.yml --scrape /path/to/prometheus.yml
```

Choose addresses that Cloudflare does not cache: a cached reply passes while
the app is down. Look for `cf-cache-status: DYNAMIC` or `BYPASS`.

Light probes keep the one-minute interval, so `UptimeProbeFailed` keeps
`for: 1m`. If you slow a probe down, keep the interval under Prometheus's
five-minute lookback, or the series goes missing between checks and the alert
never fires. Set `for:` longer than one interval, so one failed check does not
alert.

## Status pages

`status-pages.json` defines the public pages that replace Kuma's status pages:
Services, Media and Infrastructure, each with display groups of monitors named
by `uptime_name`. A monitor may appear on more than one page.
`status_dashboards.py` renders one Grafana dashboard per page into
[`provisioning_dashboards.example/json`](../../grafana/provisioning_dashboards.example/json).
Each display group gets a 24-hour state timeline and a 24-hour availability
bar. Every query aggregates `by (uptime_name)`, so the published data holds
names and states only, never URLs, hosts or container details.

```bash
python3 status_dashboards.py            # after editing status-pages.json
python3 status_dashboards.py --check    # run by validate-monitoring-config.sh
```

To publish them:

1. Copy the `status-*.json` dashboards into Grafana's provisioning `json/`
   directory. Grafana loads them within 30 seconds.
2. In Grafana, open each dashboard, choose **Share externally**, and share it
   publicly with time selection off. Note each share's access token.
3. Add the status site from the
   [Grafana Caddy example](../../grafana/caddy_snippet.conf.example) to your
   private snippet with those tokens. It redirects `/services`, `/media` and
   `/infrastructure` to the shares and returns 404 for every other path, so
   the Grafana login, API and private dashboards stay unreachable on that
   host. Validate and reload Caddy.
4. Route `status.<domain>` to Caddy, for example through a Cloudflare Tunnel
   public hostname.

This is a public, unauthenticated page. Keep the page definitions to services
you are willing to list publicly.

## Regenerate from Kuma

Uptime Kuma is retired, so this ran once against the last export. Edit the
target files by hand now, keeping one group per target and its `uptime_name`.
The original procedure, for another Kuma migration:

While Kuma is still running, export its monitors read-only. The SQL selects no
push tokens and replaces query strings with a marker:

```bash
sqlite3 -readonly "file:/path/to/kuma.db?mode=ro" < kuma-export.sql > /private/kuma-monitors.tsv
python3 kuma_to_prometheus.py /private/kuma-monitors.tsv --domain yourdomain.com
```

The generator refuses targets outside `--domain`, URLs with query strings and
unknown status rules. Inactive monitors and retired services are listed in
`PARITY.md` and not migrated. Monitors in the Kuma maintenance window named by
`--grove-maintenance` get `host="grove-host"`, so the backup mute applies to
them. Review the complete diff before committing.

## Operations

During migration, run Kuma and these checks in parallel until each route has
delivered a verified alert. Then remove Kuma's push callers and deprecate the
stack. To add a check later, add a target group with its `uptime_name` and
a [light module](#keep-public-probes-light), then reload Prometheus. To list it publicly, add the name to `status-pages.json`
and regenerate the dashboards. Kuma is no longer the source.
