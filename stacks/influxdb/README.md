# InfluxDB

InfluxDB is an open-source time-series database optimized for storing metrics, events, and analytics data.

**Website:** https://www.influxdata.com
**GitHub:** https://github.com/influxdata/influxdb

## Usage

InfluxDB stores homelab metrics from Telegraf, Grafana Agent, and direct writes.
Grafana queries it for dashboard data. InfluxDB listens on port 8086.

## Setup

1. Copy `stack.env.example` to `stack.env` and fill in required values.
2. Set PUID/PGID to match your host user so data volume ownership is correct.
3. On first start, complete initial setup via the web UI at http://localhost:8086 to create org/bucket/token.
4. Deploy: `docker compose up -d`

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| PUID | Yes | 1000 | Host UID for bind-mount file ownership |
| PGID | Yes | 1000 | Host GID for bind-mount file ownership |

## Notes

- TZ and locale come from shared.env.
- Save the operator token shown on first-run setup, it is not displayed again.
- InfluxDB 2.x uses a token-based auth model; clients need org, bucket, and token configured.

## Infisical secret delivery

Use a dedicated Infisical project with production values in `prod:/` for initialization credentials and usable operator or application tokens. Existing authorizations, organizations, buckets and measurement data remain in native storage.

Follow [secret delivery and recovery](../../documents/INFISICAL-DELIVERY.md) when adopting the
running deployment. Keep committed examples as placeholders. Preparation keeps
existing runtime configuration and does not fetch secrets or start containers.

Initialization and bootstrap settings apply to first setup. They do not prove
the current account password or token works. Verify native authentication before
marking a credential active. Preserve current accounts during migration.
