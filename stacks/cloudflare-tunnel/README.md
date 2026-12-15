# Cloudflare Tunnel (cloudflared)

Exposes services on your Docker host via Cloudflare, no port forwarding or dynamic IP. Traffic goes outbound from host → Cloudflare → your services.

**Website:** https://www.cloudflare.com/products/tunnel/
**Docs:** https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/
**GitHub:** https://github.com/cloudflare/cloudflared
**Docker image:** https://hub.docker.com/r/cloudflare/cloudflared
**Releases:** https://github.com/cloudflare/cloudflared/releases

## Quick start (token method)

1. **Cloudflare:** Zero Trust → **Networks → Tunnels → Create tunnel** (Cloudflared). Copy the **tunnel token**.
2. Copy `stack.env.example` → `stack.env` and set `TUNNEL_TOKEN=...`.
3. In the tunnel's **Public Hostnames**, add routes (e.g. `portainer.yourdomain.com` → HTTP → `localhost:9443`; `status.yourdomain.com` → `localhost:3001`). To route via Caddy, use **`http://caddy:80`** from the `cloudflared` container on **`edge-services`** (not `localhost:80`, which points at the tunnel container itself). Caddy routes by `Host`. Plain-HTTP upstream blocks should include `transport http { versions 1.1 }` so backends that only speak HTTP/1.1 do not return empty responses through Caddy 2.11+; see `scripts/patch-caddy-h1-transport.py` and stack `caddy_snippet.conf` / `.example` files. (Headscale MagicDNS names like `mylaptop.ts.yourdomain.com` resolve on the tailnet only, no tunnel route needed.)
4. Start: `docker compose up -d`.

## Config file (alternative)

1. Copy `config.yml.example` → `config.yml`. Set `tunnel`, hostnames, and services (use `host.docker.internal` for host services).
2. In `docker-compose.yml`, uncomment the `volumes` and `command` that use the config file; remove or leave empty `TUNNEL_TOKEN` if not using token.

## Configuration

| Item | Details |
|------|---------|
| **Env** | `TUNNEL_TOKEN` (from Cloudflare) or config file. See [ENV-VARS.md](../../documents/ENV-VARS.md) and [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) for TZ/locale and shared resources. |

**Benefits:** No open 80/443 on router, no dynamic DNS, origin IP hidden, DDoS protection, optional [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/applications/).

### Putting logins behind SSO (Cloudflare Access)

To protect specific subdomains (e.g. `portainer.yourdomain.com`) with SSO or one-time PIN instead of basic auth, see **[ACCESS-SSO.md](../../documents/ACCESS-SSO.md)**. Access runs at the Cloudflare edge before traffic reaches the tunnel; no Caddy or tunnel config changes are required.

## Start

`docker compose up -d` from this directory.

## Troubleshooting

### Repeated QUIC timeouts

`failed to dial to edge with quic` and `timeout: no recent network activity`
identify a tunnel-to-Cloudflare transport failure. Correlate their timestamps
with failed public probes before blaming an application or restarting Caddy.
Check outbound UDP/TCP port 7844, routing, packet loss, and resource pressure.
Do not open inbound ports or flush firewall rules to repair this outbound path.

`TUNNEL_TRANSPORT_PROTOCOL` in private `stack.env` selects `auto`, `quic`, or
`http2`. Compose passes it directly through `env_file`. The example keeps
Cloudflare's `auto` default, which starts with QUIC. Intermittently successful
QUIC connections may continue retrying without switching to TCP. For a tunnel
serving public HTTP routes, set `TUNNEL_TRANSPORT_PROTOCOL=http2` when repeated
UDP stalls are confirmed. Synchronize the generated `.env` mirror if present.
For the alternative configuration-file deployment, set `protocol: http2` in
the private config instead.

Before applying the setting, back up private configuration and verify a restore
copy. Keep the same image and routes. A temporary connector for the same tunnel
can verify TCP connectivity and maintain coverage while the original connector
is recreated. This requires explicit operational authorization. Verify four
registered connections with `protocol=http2`, the connector's internal `/ready`
endpoint on its metrics listener, and the existing public application probes.
Remove the temporary connector only after the main connector passes. Restore
the previous configuration and recreate with the prior image if acceptance fails.

HTTP/2 retains encrypted transport but does not support QUIC's post-quantum key
agreement or private UDP/ICMP routing. Verify the tunnel's routing requirements
before selecting it. It cannot prevent general Internet or Cloudflare outages.
See Cloudflare's [run parameters](https://developers.cloudflare.com/tunnel/reference/run-parameters/#protocol)
and [connection troubleshooting](https://developers.cloudflare.com/tunnel/troubleshooting/).

### "err name not resolved" but nslookup/dig shows the hostname

If the hostname resolves (e.g. you see AAAA addresses) but the browser or `curl` reports "name not resolved", either Cloudflare is only returning AAAA or your **client's DNS resolver** is (e.g. only returning AAAA, or stale cache).

**Check:** Run `dig +short <hostname> A` and `dig @1.1.1.1 +short <hostname> A`. If the first is empty but the second returns IPv4 addresses, the issue is your **default resolver**, not Cloudflare.

**Fix (client resolver):** Use a resolver that returns A records: set system or router DNS to **1.1.1.1** (or 8.8.8.8), or flush local DNS cache (e.g. `resolvectl flush-caches` on systemd-resolved, or reboot the device that fails).

**Fix (Cloudflare):** If `dig @1.1.1.1 +short <hostname> A` is also empty, in **Cloudflare Dashboard** → your domain → **DNS** ensure the hostname's record is **Proxied** (orange cloud). Proxied CNAMEs for tunnels normally get both A and AAAA from Cloudflare.

## Secrets manager delivery

When Infisical supplies `TUNNEL_TOKEN`, preserve the existing token and stage it in a mode-0600 local cache before deployment. Verify exact read-back and the complete Compose model before removing old env assignments. Use the deployment command that includes the cache. The connector reads its token from the environment and starts without fetching from Infisical, so it can provide ingress for the secrets service. Preserve tunnel identity, routes, transport, and access policies during migration. Preparation does not fetch or rotate the token.
