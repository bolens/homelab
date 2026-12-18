# Implementation plan

Retrospective record. Base `a6d88b5c`, inspected revision
`1a9a1ade1f6ddb578670b316741093607d7230cd`, isolated worktree on
`chore/retire-tailscale-headscale`. Unrelated working-copy changes were preserved.

## Source ownership

- `stacks/pangolin/`: Compose and the passthrough overlay, environment example,
  metadata, preparation, Pangolin and Traefik configuration examples, README and
  per-stack ignore rules for live state. Owns FR-001 to FR-007.
- `stacks/headscale/` and `stacks/tailscale-exporter/`: deprecated metadata and
  retirement notices. Prometheus, Caddy and local-host examples drop their jobs
  and routes. Owns FR-008.
- `scripts/build-topology.py`, `documents/MONITORING.md`,
  `documents/ACCESS-SSO.md`, `.specify/memory/project-guide.md`,
  `stacks/obsidian-sync/`, `stacks/seerr/` and `stacks/cloudflare-tunnel/`:
  NetBird and LAN-link guidance in place of Tailscale and Cloudflare Mesh. Owns
  FR-008.
- `stacks/gotify/docker-compose.forge-fallback.yml` with its environment example,
  preparation message and README. Owns FR-009.
- Generated catalog, topology and Pages output are regenerated from source and
  never edited by hand.

## Design

Traefik is the only public listener. Pangolin's HTTP provider supplies routers
for managed resources. A file provider adds a TCP `HostSNI` router for the NetBird
hostname with TLS passthrough and PROXY protocol v2 to the NetBird proxy on a
shared external network. `allowACMEByPass` on the `websecure` entrypoint lets
the NetBird proxy's TLS-ALPN challenges through. The `web` entrypoint is internal
only. A long read timeout supports large uploads. The Badger plugin enforces
Pangolin authentication and applies the resource rules. Gerbil is omitted, and
`gerbil.base_endpoint` remains set only because configuration validation
requires it.

## Constitution check

- **Portable example**: placeholders only; the bind address, port, subnet and
  passthrough network are environment settings.
- **Security-relevant contract**: public ingress, published ports and a shared
  network are explicit and documented. IPv6 is not published.
- **Secrets**: none in source. Live values are in Infisical and owner-only files.
- **Preparation**: idempotent, copies examples without overwriting, prints no
  values and starts no containers.
- **Operations**: the owner authorized the live setup. Router forwarding was
  changed by the owner.

## Recovery

The previous router forward, Cloudflare DNS records and tunnel ingress list were
recorded before cutover. The tunnel configuration copy and the NetBird proxy's
previous Caddyfile were kept so the public 443 path can be restored to the NetBird
proxy. Pangolin's state is covered by a daily Restic snapshot with an online
SQLite copy and a restore check on every run (CR-001, resolved).
