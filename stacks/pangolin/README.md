# Pangolin

Self-hosted identity-aware reverse proxy. Publishes selected applications on
your own public IP with Pangolin login (local accounts or an OIDC provider such
as Authentik) in front, without Cloudflare's request-size limits. Use it for
applications that the Cloudflare Tunnel cannot carry well, such as registry
pushes or large uploads.

**Website:** https://pangolin.net
**Docs:** https://docs.pangolin.net
**GitHub:** https://github.com/fosrl/pangolin
**Docker image:** https://hub.docker.com/r/fosrl/pangolin

## Design

This example runs Pangolin Community Edition without its Gerbil tunnel. All
targets are reachable on the local network, so every resource uses a Local
site and no WireGuard ports are published. Traefik terminates public TLS on
the configured host port and asks Pangolin's Badger middleware to check each
request.

- **Public ports:** TCP only, on `PANGOLIN_HTTPS_BIND:PANGOLIN_HTTPS_PORT`.
  Port 80 is not used. Certificates use the TLS-ALPN-01 challenge, so public
  TCP 443 must reach Traefik before Let's Encrypt can issue them.
- **TLS passthrough:** hostnames that another proxy must terminate (for
  example a NetBird control plane that needs gRPC end to end) are routed by
  SNI in `dynamic_config.yml` and never reach Badger. Traefik sends PROXY
  protocol v2, so the backend must accept it from Traefik only. Do not create
  a Pangolin resource with the same hostname. `allowACMEByPass` on the
  `websecure` entrypoint lets the backend renew its own TLS-ALPN certificates.
  For a Caddy backend on the shared network, add this to its global options
  (use that network's subnet):

  ```caddyfile
  servers {
      listener_wrappers {
          proxy_protocol {
              allow 172.28.55.0/28
              fallback_policy ignore
          }
          tls
      }
  }
  ```
- **No private-network clients:** keep private access in
  [NetBird](../netbird/README.md). This stack does not enable Pangolin clients.

Pangolin's login does not apply to traffic that reaches an application by
another route, such as private DNS over NetBird. Keep the application's own
authentication enabled.

## Setup

1. Run `./prepare-stack.sh`. It creates `stack.env`, `config/config.yml` and
   the Traefik files from their examples without overwriting existing files,
   and syncs `stack.env` to `.env` for Compose port and subnet interpolation.
   Set `PANGOLIN_SUBNET` to a free range when Docker's default pools are
   exhausted.
2. In `config/config.yml`, set `app.dashboard_url`, `domains.domain1.base_domain`
   and `server.secret` (`openssl rand -hex 32`). Keep the file private.
3. In `config/traefik/dynamic_config.yml`, replace `pangolin.yourdomain.com`
   and either remove the TLS passthrough example or set its hostname and
   backend. With passthrough to a container on another Compose network, set
   `PANGOLIN_PASSTHROUGH_NETWORK` and add `-f docker-compose.passthrough.yml`.
4. Create a DNS-only (not proxied) record for the dashboard and for each
   resource hostname, pointing at your public IP.
5. Forward public TCP 443 to `PANGOLIN_HTTPS_BIND:PANGOLIN_HTTPS_PORT`.
6. Start: `docker compose up -d`.
7. Open the dashboard. On first start Pangolin logs a one-time setup token;
   use it to create the server administrator.

## Large uploads (container registries)

Traefik sets no request-body limit. The example raises the entrypoint read
timeout so that long blob uploads are not cut off. Do not attach a body-
buffering WAF middleware to registry hostnames.

For a registry such as [Harbor](../harbor/README.md), create an HTTP resource
on the Local site with an HTTPS target on the registry's proxy, set the
upstream Host header and TLS server name to the registry hostname, and add
these rules ahead of the default authentication:

| Priority | Action | Match | Value |
| --- | --- | --- | --- |
| 1 | Bypass Auth | Path | `/v2` |
| 2 | Bypass Auth | Path | `/v2/*` |
| 3 | Bypass Auth | Path | `/service/token` |

The registry enforces its own authentication on those paths. The web UI stays
behind Pangolin login.

## Single sign-on (Authentik)

1. In Authentik, create an OAuth2/OpenID provider (confidential client, the
   `openid`, `email` and `profile` scope mappings) and an application, and bind
   only the users who should reach Pangolin.
2. In Pangolin, open **Server Admin → Identity Providers**, add an OAuth2/OIDC
   provider, and copy the redirect URL it shows
   (`https://pangolin.yourdomain.com/auth/idp/<id>/oidc/callback`) into the
   Authentik provider as a strict redirect URI.
3. Enter the client ID, client secret, and the authorize and token URLs from
   `https://authentik.yourdomain.com/application/o/<slug>/.well-known/openid-configuration`.
   Keep the identifier path `sub`.
4. Keep **Manual** provisioning and add each user to the organization with
   identity provider Authentik and the username set to their `sub` claim.
   Keep the internal admin account for break-glass access.

If you create the provider outside the Authentik admin UI (blueprint, API or
`ak shell`), set `grant_types` to `authorization_code` and the authentication
flow explicitly. Otherwise Authentik rejects the login with "Invalid
grant_type for provider".

## Backup

Back up the stack directory, including `config/` (`config.yml`, Traefik's
`letsencrypt/acme.json`, and any `key` files), with a consistent copy of
`config/db/db.sqlite`. Pangolin can keep running: copy the database with
SQLite's online backup API inside the container, for example with the bundled
`better-sqlite3` module:

```bash
docker exec pangolin mkdir -p /app/config/.backup
docker exec pangolin node -e "const D=require('better-sqlite3');new D('/app/config/db/db.sqlite',{readonly:true}).backup('/app/config/.backup/db.sqlite')"
```

Back up `.backup/db.sqlite` in place of the live file, leave out Traefik access
logs, then delete `.backup`. Verify a restore by comparing file hashes, running
`pragma integrity_check` and starting the same image on the restored
`config/` with `--network none`.

## Troubleshooting

- **Certificate errors right after setup:** public TCP 443 must reach Traefik
  for TLS-ALPN-01. Check `config/traefik/logs` and the ACME log lines.
- **Passthrough host shows Pangolin's certificate:** the SNI router hostname does
  not match, or a Pangolin resource uses the same hostname.
- **Registry push fails with 401 loops:** confirm the Bypass Auth rules for
  `/v2/*` and `/service/token` are enabled and ordered first.
