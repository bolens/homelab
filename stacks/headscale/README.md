# Headscale: retired mesh VPN control server

Retired mesh VPN example, retained for historical reference and rollback. Current
private access uses NetBird.

See [NetBird](../netbird/README.md) for new installations.

Before retiring a running instance, confirm that no nodes remain registered
(`headscale nodes list`) and that each client has a working NetBird path. Stop the
container only after acceptance, and keep its configuration and data volume until
rollback is no longer needed. Remove its Prometheus jobs, blackbox probes, Caddy
snippet and public DNS record in the same change.

## Legacy deployment reference

Self-hosted implementation of the Tailscale control server. Lets you run your own Tailscale-style mesh VPN and use Tailscale clients (or headscale-specific options) to connect.

**Website:** https://headscale.net
**Docs:** https://headscale.net/docs/
**GitHub:** https://github.com/juanfont/headscale
**Docker image:** https://hub.docker.com/r/headscale/headscale
**Releases:** https://github.com/juanfont/headscale/releases

## Quick start

1. **Prepare and edit config**
   - Run `./prepare-stack.sh`. It creates `stack.env`, the configured
     `HEADSCALE_CONFIG_PATH`, and the Caddy snippet without overwriting them.
   - Edit the generated config and set at least:
     - `server_url`: public URL (e.g. `https://headscale.yourdomain.com`), required for clients.
     - `dns.base_domain`: a domain you control for MagicDNS (e.g. `ts.yourdomain.com`).
2. **Deploy**
   - **Portainer:** Set `HEADSCALE_CONFIG_PATH` to the absolute host path of the
     generated config and ensure that path is available to the Docker host.
   - **CLI:** From the stack directory:
     ```bash
     docker compose up -d
     ```
   - To change config later: edit the file at `HEADSCALE_CONFIG_PATH` and
     recreate the container.
3. **Caddy:** Reverse-proxy your Headscale hostname to `http://headscale:8080`.
4. **First use:** Create a user and pre-auth keys; see [Getting started](https://headscale.net/stable/usage/getting-started/).

The config is bind-mounted read-only. Headscale state remains in the
`headscale_data` named volume.

## Configuration

| Item | Details |
|------|---------|
| **Ports** | 8080 (API/HTTP), 9090 (metrics). Proxied via Caddy; host ports for direct access if needed. |
| **Network** | `ingress-admin` for Caddy; internal `telemetry` for Prometheus metrics |
| **Image** | headscale/headscale (Docker Hub) |
| **Config** | Bind-mounted from `HEADSCALE_CONFIG_PATH` to `/etc/headscale/config.yaml` (read-only). |
| **Storage** | Config bind mount plus `headscale_data` named volume for DB and keys |

## CLI

Use the Headscale CLI (install separately) and point it at your server URL, or run commands inside the container, e.g.:

```bash
docker exec headscale headscale users list
docker exec headscale headscale preauthkeys create --user myuser --reusable
```

## Selected security release

The stack pins 0.29.8.
[0.29.7](https://github.com/juanfont/headscale/releases/tag/v0.29.7) requires
Tailscale clients at least 1.80.0. Upstream recommends 1.104.4 or newer for the
separate Tailscale SSH security fixes. Updating this server image does not update
node clients. Preserve existing configuration, database and keys when rehearsing
the update, and verify registration, OIDC and configured metrics access.

## Infisical secret delivery

Use a dedicated Infisical project with production values in `prod:/` for the persistent Noise private key and any configured OIDC client secret. Preserve native user, node, route and enrollment records with the same server identity.

Follow [secret delivery and recovery](../../documents/INFISICAL-DELIVERY.md) when adopting the
running deployment. Keep committed examples as placeholders. Preparation keeps
existing runtime configuration and does not fetch secrets or start containers.
