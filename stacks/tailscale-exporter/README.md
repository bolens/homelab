# tailscale-exporter: retired tailnet exporter

Retired monitoring example, retained for historical reference. It reported on a
Tailscale tailnet, which current private access replaces with NetBird.

See [NetBird](../netbird/README.md) for new installations; NetBird peer health is
covered by that stack's own monitoring.

Before retiring a running instance, remove its Prometheus job, stop the container,
and revoke its Tailscale API key in the Tailscale admin console.

## Legacy deployment reference

tailscale-exporter is a Prometheus exporter that exposes tailnet device and network metrics.

**GitHub:** https://github.com/davidsbond/tailscale-exporter

## Usage

This exporter scrapes your Headscale server over gRPC and exposes metrics on port 9250 for Prometheus.
It runs on the `telemetry` network alongside Prometheus and Headscale stacks.
The Caddy snippet exposes the metrics endpoint at tailscale-exporter.home / tailscale-exporter.local for internal access only.

## Setup

1. Copy `stack.env.example` to `stack.env` and fill in required values.
2. Run `./prepare-stack.sh` to copy env and Caddy snippet files.
3. Generate a Headscale API key: `headscale apikeys create` and set `HEADSCALE_API_KEY`.
4. Deploy: `docker compose up -d`

## Rotate the API key

Run `./rotate-api-key.sh` from any directory. The script creates a one-year
Headscale API key, atomically updates the ignored `stack.env`, recreates only
the exporter, checks its logs for authentication failures, and then expires
the prior exporter key. Credential values are never printed.

The host needs Docker Compose and `jq`, plus permission to access Docker. The
defaults assume containers named `headscale` and `tailscale-exporter`. Override
`HEADSCALE_CONTAINER`, `TAILSCALE_EXPORTER_CONTAINER`, or
`HEADSCALE_API_KEY_EXPIRATION` when another machine uses different names or a
different lifetime.

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| HEADSCALE_ADDRESS | Yes | headscale:50443 | gRPC address of the Headscale server |
| HEADSCALE_API_KEY | Yes | *** | Headscale API key for authentication |
| HEADSCALE_INSECURE | No | false | Skip TLS verification for gRPC connection |

## Notes

- Keep this exporter internal-only; do not expose metrics publicly.
- Both this stack and the Headscale stack must share the same Docker network.
- Set `HEADSCALE_INSECURE=true` only if Headscale uses a self-signed cert on the gRPC port.
