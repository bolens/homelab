# Alertmanager

Prometheus Alertmanager for routing alerts (email, webhooks, chat, etc.) based on labels. Use it together with the Prometheus stack in this repo to turn metrics into actionable notifications.

**Website:** https://prometheus.io/docs/alerting/latest/alertmanager/
**Docs:** https://prometheus.io/docs/alerting/latest/overview/
**Docker image:** https://hub.docker.com/r/prom/alertmanager
**GitHub:** https://github.com/prometheus/alertmanager

## Quick start

1. Ensure **Prometheus** is already running and scraping your targets.
2. Copy `stack.env.example` → `stack.env` and adjust if needed (optional: set `ALERTMANAGER_CONFIG_PATH` for Arcane).
3. Create private `secrets/gotify-webhook-token` matching the Gotify stack GOTIFY_BRIDGE_TOKEN, readable by Alertmanager. Copy `alertmanager.yml.example` to `~/.config/alertmanager/alertmanager.yml` (create the directory if needed). Edit that file to add receivers (email, webhooks, chat).
4. Start the stack:

   ```bash
   docker compose up -d
   ```

5. Expose Alertmanager via Caddy (e.g. `https://alertmanager.yourdomain.com`) using the example site block in the main Caddyfile; internally it listens on port `9093`.

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Access**  | Via Caddy only (no host port; reverse-proxy to `alertmanager:9093`)    |
| **Config**  | Copy `alertmanager.yml.example` to `~/.config/alertmanager/alertmanager.yml` (or set `ALERTMANAGER_CONFIG_PATH` to the absolute path). Edit that file for receivers and routes. |
| **Volume**  | `alertmanager_data` (Alertmanager state: silences, notification log)   |
| **Network** | Internal `telemetry` for Prometheus/Gotify adapter; `ingress-admin` for Caddy; `mail-clients` for SMTP |
| **Env**     | See `stack.env.example` and `documents/ENV-VARS.md` for TZ/locale.     |

**Arcane:** Set `ALERTMANAGER_CONFIG_PATH` in the project environment to the **absolute path** of your `alertmanager.yml` on the host (e.g. `/home/youruser/.config/alertmanager/alertmanager.yml`), since `HOME` may be unset.

### Integrating with Prometheus

- Add an `alerting` block in your Prometheus config so it knows where to send alerts. The main repo's `stacks/prometheus/prometheus.yml.example` includes this; if you use that file, Prometheus already points at `alertmanager:9093`. Add alert rules (e.g. `rule_files` or recording rules) as needed.
- Ensure the **Alertmanager** and **Prometheus** stacks are on `telemetry`.

### Receivers

The example routes all five notification categories through the authenticated internal **Gotify adapter** at `http://gotify-alertmanager:8080/alertmanager/<channel>`. Deploy [Gotify](../gotify/README.md) on `telemetry`, configure its five application tokens, and set the private `secrets/gotify-webhook-token` file to the same bearer secret as GOTIFY_BRIDGE_TOKEN. The adapter preserves firing/resolved status, labels, annotations, and severity priority. Its port is not published. Keep receiver names, grouping, inhibition, SMTP fallbacks, and route timings during migration.

### Uptime routing

Alerts labelled `category="uptime"` come from the
[Prometheus uptime checks](../prometheus/uptime/README.md) that replaced Uptime
Kuma. Each failure goes to two receivers:

- **Gotify:** probe failures go to the Blackbox critical channel. Container
  and heartbeat failures go to the infrastructure channel. Recoveries are
  sent. Reminders repeat every 30 minutes, or daily for once-a-day heartbeats.
- **Email:** `uptime-email-receiver` sends each failure once. It sends no
  recovery mail. `repeat_interval` is just under the notification log's
  default 120-hour retention, so a long outage sends one reminder about every
  five days. Keep the real recipient only in your private copy.

The `grove-daily-backup` time interval mutes alerts labelled
`host="grove-host"` from 04:00 to 04:15 America/Denver, while that host's
backup stops its writers. Alertmanager does not inherit mute intervals, so
every leaf route names it. An alert still firing when the window ends notifies
normally. A Node Exporter `InstanceDown` alert inhibits uptime alerts for the
same `host`. Test routes offline with `amtool config routes test --tree
category=uptime host=grove-host kind=probe`.

Other options (edit your copy at `~/.config/alertmanager/alertmanager.yml`):

- **Email**: Use `email_configs` with your **postfix** SMTP relay stack (e.g. `smarthost: smtp-relay:587`). For **internal-only** (no external delivery), deploy the **mailpit** stack and set Postfix `RELAYHOST=mailpit:1025`; alerts will appear in the Mailpit web UI. See [stacks/postfix/README.md](../postfix/README.md#internal-only-mailing-mailpit) and [stacks/mailpit/README.md](../mailpit/README.md).
- **Other webhooks**: Chatbots, PagerDuty, Opsgenie, etc.

For advanced routing (inhibition, grouping by environment, etc.) see the official Alertmanager documentation.


### Private credential delivery

The pinned image is Alertmanager 0.35.1. Since 0.34.2, cross-origin API access is
disabled by default. Keep that default for the same-origin UI and server-side
clients; do not add a wildcard CORS flag to work around a client error. See the
[upstream release notes](https://github.com/prometheus/alertmanager/releases/tag/v0.34.2).
[0.35.0](https://github.com/prometheus/alertmanager/releases/tag/v0.35.0) replaces
`--enable-feature=auto-gomemlimit` with `--auto-gomemlimit` and requires named
event-recorder outputs; this service sets neither.

When Gotify's `GOTIFY_BRIDGE_TOKEN` is managed in Infisical, keep its producer
project as the canonical source. Stage that single unchanged key with:

```sh
install -d -m 700 secrets
python3 stage-infisical-token.py --domain https://secrets.example.com \
  --project-id GOTIFY_PROJECT_ID --profile YOUR_PROFILE \
  --output secrets/gotify-webhook-token
```

The helper reads only the producer key from `prod` at `/`, disables expansion and
imports, never prints values and refuses an existing destination. It does not
rotate the token or modify Infisical. Keep `secrets/` private and give the file
mode `0600` with ownership readable by the image's `nobody` user (UID 65534 in this
image). Docker resolves the host bind mount; do not loosen the directory to make
it traversable by the container user. The dedicated read-only mount is
`/etc/alertmanager/gotify-webhook-token`. Do not keep credentials in the templates
directory or put values in `stack.env`.

After independently verifying the file matches the producer, record a private
SHA-256 fingerprint and require an offline check before `up`, `create`, `start`
or `restart` in your local maintenance wrapper:

```sh
python3 stage-infisical-token.py --check-file secrets/gotify-webhook-token \
  --fingerprint-file secrets/gotify-webhook-token.sha256
```

Run that check as the file owner or an authorized root operator. Normal restarts
use the verified local file and do not depend on Infisical availability. A changed
or missing file must stop deployment for review. Keep the wrapper and fingerprint
private. When migrating a legacy template-directory token, replace only its
receiver credential-file references, verify every receiver with `amtool
check-config` and offline `amtool config routes test`, then remove the obsolete
copy after successful live verification. Preserve silences and notification-log
storage through a verified quiesced backup; do not post synthetic alerts to live
receivers as a routing test.
