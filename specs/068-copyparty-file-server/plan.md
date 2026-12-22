# Implementation plan: copyparty replaces Seafile and OASIS

**Spec**: [spec.md](spec.md)

## Source ownership

| Surface | Owner |
| --- | --- |
| Stack contract | `stacks/copyparty/` (Compose, `stack.env.example`, `stack.yaml`, `prepare-stack.sh`, `caddy_snippet.conf.example`, `copyparty.conf.example`, README) |
| Retirement record | `documents/RETIRED-STACKS.md` |
| Credential staging | `scripts/stage-infisical-stack-env.py` |
| Examples that listed the retired stacks | Prometheus blackbox targets, Uptime Kuma baseline, local hosts, `ENV-VARS.md`, `ACCESS-SSO.md`, `MARIADB-UPGRADES.md`, `topology.yaml` |
| Generated output | `make docs-generate`, `make pages-generate` |
| Live deployment | Private Arcane project on the primary host, private Caddy snippet, Cloudflare tunnel and DNS, NetBird zone, Infisical project. Private records stay outside Git. |

## Constitution checks

- **Portable public example**: placeholders only; the live hostname, project IDs
  and passwords stay in private records.
- **Security-relevant contract**: no ports, no privileges, no Docker socket, no
  host networking. Capabilities are dropped and `no-new-privileges` is set.
  Public ingress uses the existing tunnel and Caddy pattern.
- **Secrets**: Infisical is canonical. The cache is mode 0600 in a 0700
  directory. Values are never printed.
- **Data**: the owner confirmed the retired stacks hold no data to preserve. Live
  removal of their containers and volumes needs explicit approval.

## Design decisions

1. **Credential delivery.** Tests against the pinned image showed copyparty
   does not expand `${VAR}` in `[accounts]` keys or values, or in volume
   permissions inside a configuration file, but does expand them in
   command-line arguments. The account and volume are therefore command
   arguments, escaped as `$${...}` in Compose. The password reaches the
   container through an env-file override (`docker-compose.infisical.yml`)
   rather than Compose interpolation, so the portable example needs no
   placeholder password. copyparty refuses an unset variable but accepts an
   empty one, so an entrypoint guard refuses an empty value.
2. **Username check.** Without `usernames`, copyparty identifies an account by
   password alone. The example enables it.
3. **Client addresses.** Caddy has no trusted-proxy configuration, so each
   copyparty site sets `X-Real-IP` explicitly: `Cf-Connecting-IP` on the tunnel
   origin and `{remote_host}` elsewhere. copyparty trusts the header only from
   private sources.
4. **State.** `/cfg` is a named volume for sessions, shares and the index.
   `copyparty.conf` is bind-mounted read-only over `/cfg/copyparty.conf`.
5. **Placement.** The primary host's Arcane manager owns the project, matching
   most applications. The Cloudflare tunnel on that host serves most public
   hostnames.
