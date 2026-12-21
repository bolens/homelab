# NetBird

Self-hosted [NetBird](https://netbird.io/) control plane: WireGuard-based mesh VPN with a web dashboard, embedded identity (Dex), and combined management/signal/relay in one server image ([NetBird Docs](https://docs.netbird.io/selfhosted/selfhosted-quickstart)).

**Website:** https://netbird.io  
**Docs:** https://docs.netbird.io/selfhosted/selfhosted-quickstart  
**GitHub:** https://github.com/netbirdio/netbird  
**External reverse proxy (Caddy):** https://docs.netbird.io/selfhosted/external-reverse-proxy#caddy-combined  

## Release and ingress requirements

The maintained images are NetBird server **0.85.1** and dashboard **v2.102.1**,
with immutable registry digests in Compose. Review release notes, back up and
restore-test application state, then update explicit versions and digests
together. Do not deploy a floating `latest` tag or let an unattended updater
migrate the datastore.

Upgrading from 0.83.x crosses the [0.84.0 management migration](https://github.com/netbirdio/netbird/releases/tag/v0.84.0).
The server automatically adds a hardware UUID column to peer metadata. To roll
back, restore the verified pre-upgrade datastore with its matching images and
configuration.

NetBird 0.83 migrates peer connection state on first server startup. Restore the
pre-upgrade datastore if you need to return to 0.82. See the
[0.83.0 release notes](https://github.com/netbirdio/netbird/releases/tag/v0.83.0).

Native agents require TLS HTTP/2 gRPC for management and signal. Caddy must use
`h2c` to the server for those requests. Keep `versions h2c` in that transport;
forcing HTTP/1.1 breaks native clients. Relay uses WebSockets through HTTPS.

[Cloudflare public hostname tunnels do not support gRPC](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/use-cases/grpc/).
They can serve the dashboard and HTTP endpoints but cannot be the sole ingress
for a fully functional native VPN. Use directly reachable Caddy HTTPS with a
DNS-only public record, or a public server. Keep Cloudflare Access login gates
off native management, signal, relay and OAuth endpoints. NetBird authenticates
these protocols itself. A separate administrative dashboard alias may use a
tunnel, with the management origin still reachable directly.

Forward public TCP 443 to the dedicated Caddy listener and UDP 3478 to NetBird.
When the Docker host also runs an administrative HTTPS service, use a separate
Caddy host port and forward external 443 to that port. Never forward the host's
administrative UI. STUN's hostname must resolve to the actual origin, not
Cloudflare proxy addresses. Keep DNS updated when the WAN address changes.
TLS-ALPN certificate validation uses TCP 443, so public port 80 is unnecessary.

## Adopt reviewed custom images

Keep the server, flow receiver and flow enricher on the same qualified backend
release. Private enterprise recipe artifacts belong in Harbor; an ordinary
reviewed dashboard recipe can use GHCR. Apply immutable references through the
actual deployment owner and its recovery mirror. Keep these portable examples
on their documented vendor defaults.

Before a backend change, verify the existing encrypted recovery point with a
compatible database restore, then rehearse the migration on copied state with
isolated networking. Preserve configured peer IDs/IPs, users, groups, policies,
DNS records, credentials and OIDC keys. Record the composite relay-health
baseline separately: its advertised public relay and certificate probes cannot
pass in a fixture without access to those endpoints. Verify native clients and
the real proxy path after cutover.

In upstream 0.85.1 combined mode, `/relay` runs on the management listener while
the standalone relay-listener list stays empty. The native health endpoint can
therefore return 503 with `listeners: null` even when `certificate_valid: true`
confirms a successful TLS WebSocket probe. See the
[combined handler](https://github.com/netbirdio/netbird/blob/v0.85.1/combined/cmd/root.go)
and [native health check](https://github.com/netbirdio/netbird/blob/v0.85.1/relay/healthcheck/healthcheck.go).
A reviewed fix must report the multiplexed `ws` route while retaining the native
connection and certificate checks. Require trusted TLS and recovery to return
200, and independently test broken WebSocket routing, untrusted certificates and
an unreachable relay for 503 after the response cache expires. Publish the
server repair as a new immutable revision; unchanged qualified flow components
can retain their existing digests. Verify native peers and protected records
after the server-only recreation.

Retain independent trusted LAN and recovery-VPN control before a backup that
pauses native clients or a backend restart. Use that independent route for the
entire maintenance operation, and avoid concurrent maintenance over the VPN
being paused. Preserve the existing watchdog's pause/resume ownership and the
original running set; keep normal backup retention unchanged.

## Refresh official image pins

This public example selects upstream images. The pin helper does not apply or
test source patches. If you maintain a derived image, rebuild it separately
and verify the patched behavior before selecting it for deployment.

From this directory, preview the changes, review the
[server](https://github.com/netbirdio/netbird/releases) and
[dashboard](https://github.com/netbirdio/dashboard/releases) release notes,
then apply and test the update.

```bash
python3 update_images.py
python3 update_images.py --write
python3 -m unittest discover -s .
git diff -- docker-compose.yml README.md
```

The helper matches each Docker Hub `latest` digest to a unique stable version
among recent tags. It edits only the two Compose image references and the
version summary above. It does not pull images, read runtime files or deploy.
To select reviewed versions, pass both `--server 0.85.1 --dashboard v2.102.1`
with your chosen tags on both runs. An omitted tag defaults to automatic
selection. If a release changes configuration or routing, adapt the public
examples and tests before deploying. Follow [Backup](#backup) for live checks.

## Quick start

1. Run `./prepare-stack.sh` (creates `stack.env`, `dashboard.env`, `config.yaml`, `caddy_snippet.conf` when missing).
2. Edit `config.yaml`:
   - Set `authSecret` and `store.encryptionKey` (see generation commands below).
   - Replace `netbird.example.com` with your public hostname (`exposedAddress`, `auth.issuer`, `auth.dashboardRedirectURIs`).
3. Edit `dashboard.env` so `NETBIRD_MGMT_*` and `AUTH_AUTHORITY` use the **same** `https://` hostname and port clients will use (typically `https://netbird.example.com` with no path).
4. Import the stack's `caddy_snippet.conf` into your main Caddyfile (this repo's Caddy stack imports `stacks/*/caddy_snippet.conf`).
5. Validate with `docker compose --env-file stack.env config --quiet`, then deploy
   with `docker compose --env-file stack.env up -d`. Preparation preserves existing
   files and starts no containers. It creates new configuration with owner-only
   permissions. Missing config bind sources fail instead of creating directories.

**Arcane:** Set `NETBIRD_CONFIG_PATH` in the stack environment to the **absolute** path of `config.yaml` on the host (compose defaults to `./config.yaml` relative to the stack dir).

## Secrets

Run on your machine; do not commit outputs:

```bash
# Relay auth secret (paste into config.yaml → server.authSecret)
openssl rand -base64 32

# SQLite store encryption key (paste into config.yaml → server.store.encryptionKey; keep any trailing =)
openssl rand -base64 32
```

## Infisical delivery

Create a dedicated project and store `NETBIRD_AUTH_SECRET` and
`NETBIRD_STORE_ENCRYPTION_KEY` in environment `prod`, path `/`. Each must be a
base64-encoded 32-byte random value. Preserve existing keys on an established
installation. Verify exact read-back before adopting generated values.

With an authenticated Infisical CLI, Python 3 and PyYAML:

```bash
install -d -m 700 /private/netbird
python3 stage-infisical-config.py --domain https://secrets.example.com/api \
  --project-id PROJECT_ID --hostname netbird.example.com \
  --output /private/netbird/config.yaml.candidate
```

The helper fetches keys without printing them, replaces only the two secret
fields and public origin fields in the public template, and refuses overwrite.
It does not merge an existing runtime configuration. For an existing deployment,
merge verified keys privately while preserving every other setting. Install the
reviewed candidate as a mode-0600 `config.yaml` or set `NETBIRD_CONFIG_PATH`.
Do not attach Infisical bootstrap credentials to NetBird containers. Startup
reads the local config and remains independent of Infisical availability.

Optional embedded-owner bootstrap credentials and the IdP session cookie key
also belong in Infisical when used. Configure an initial owner through upstream's
`server.auth.owner` mechanism before unrestricted public exposure. In server
0.82.0, `owner.password` must contain a bcrypt hash, despite its field name.
Keep the actual login password in Infisical and hash it privately. Remove that
bootstrap stanza after successful login. It must not reset an existing account.
Enable native MFA through the owner's account settings and retain recovery
material outside the running service.

## Dynamic public DNS

`update-cloudflare-dns.py` updates one existing DNS-only A record, refusing an
unexpected hostname, record type or proxy policy. Run it periodically on a host
behind the same WAN connection as NetBird. It uses a private env file containing
`CLOUDFLARE_API_TOKEN`, ideally a token limited to DNS editing in the target zone.
Reuse the existing protected Infisical-delivered cache where it is already owned
by shared ingress rather than distributing the token to VPN containers.

```bash
python3 update-cloudflare-dns.py --token-env-file /private/caddy/cache.env \
  --zone-id ZONE_ID --record-id RECORD_ID --hostname netbird.example.com
```

A failed lookup or identity check leaves the record untouched. Schedule the
command through the host's service manager and monitor failures. DNS updating
must not be a synchronous NetBird startup dependency.

## Networking

| Path | Backend |
|------|---------|
| gRPC (`Content-Type: application/grpc*`) | `netbird-server:80` (h2c) |
| `/relay*`, `/ws-proxy/*`, `/api/*`, `/oauth2/*` | `netbird-server:80` |
| Everything else | `netbird-dashboard:80` |

- **TCP:** No host ports; HTTPS is terminated at Caddy on the shared `ingress-admin` network.
- **UDP:** STUN is published on the host as `${NETBIRD_STUN_HOST_PORT:-3478}` → container `3478/udp`. This port must be reachable from the internet for NAT traversal; it cannot go through an HTTP reverse proxy.

## First login

Open `https://<your-hostname>/setup` when no users exist to create the first admin (see [quickstart troubleshooting](https://docs.netbird.io/selfhosted/selfhosted-quickstart#troubleshoot)).

## Clients

Install NetBird agents from [Installation](https://docs.netbird.io/how-to/installation); point self-hosted installs at your management URL as described in the self-hosted docs.

## Dependencies

- **Caddy** (or another proxy) must support **HTTP/2**, **gRPC**, and **WebSocket** to `netbird-server` per [External reverse proxy](https://docs.netbird.io/selfhosted/external-reverse-proxy).
- Optional external IdP (Authentik, Keycloak, etc.) can be added in the dashboard; see [Identity providers](https://docs.netbird.io/selfhosted/identity-providers).

## Backup

Persisted state lives in the `netbird_data` volume and in `config.yaml`. Include
all SQLite databases, embedded identity state, caches, configuration and the
matching encryption keys. A standalone Caddy deployment also needs its data,
certificates and configuration. Follow the repository's
[Restic recovery procedure](../../documents/BACKUP-AND-RECOVERY.md): quiesce
writers, record the actual snapshot ID and covered paths, restore into isolated
storage, compare hashes and run SQLite integrity checks before an upgrade.

After maintenance verify authenticated login, account/peer counts, policies,
management and signal gRPC, relay operation and UDP STUN from the intended
external path. A dashboard response or healthy container alone is insufficient.
Restore verified state with its prior compatible images if preservation fails.
Remove disposable database staging and restores after acceptance, preserving
normal Restic retention. See [upstream backup guidance](https://docs.netbird.io/selfhosted/selfhosted-guide#backup).

## Native clients alongside another VPN

Choose an unused overlay range before enrolling permanent peers. Avoid overlapping
Tailscale's CGNAT range, LANs, Docker networks and other routed networks. Preserve
the existing VPN interface and DNS ownership; explicitly blacklist its interface
in NetBird and disable NetBird DNS management when the existing resolver must
remain authoritative. Use a distinct WireGuard listen port. Verify both VPNs
after enrollment and after client restart.

Use a peer DNS zone below a separate child name, for example
`peers.vpn.example.com` when management uses `vpn.example.com`. Using the
management hostname itself as the authoritative peer zone can shadow its
upstream records. In client 0.82.0, a missing management AAAA cache entry can
fall through to the peer zone and return NXDOMAIN instead of NODATA. Check
both A and AAAA responses from a DNS-managed peer. Peer DNS records follow
access policy, and clients with DNS management disabled keep their existing
resolver configuration.

For host SSH, install a native agent rather than exposing a container shell.
Enable the client SSH server and the peer's management-side SSH setting. Retain
JWT authentication and strict host-key verification. Use dedicated administrator
source groups and `netbird-ssh` policies mapping group IDs to explicit local
usernames. The administrator user must belong through `auto_groups`; peer group
membership alone does not authorize its SSO identity. Permit root only on hosts
that require it.

Disable overlapping bootstrap all-to-all or TCP SSH grants after preparing
replacement connectivity policies. NetBird combines ALLOW rules: a broad rule
can grant every active user access to every local username on an SSH-enabled
peer. An empty authorized-user list also means unrestricted local usernames.
Verify an allowed command and a forbidden local-user login on the actual host.
Include native agent identity, service/plugin configuration and runtime state in
the existing verified backup flow.

## Split DNS rollout

For staged application DNS enrollment alongside Cloudflare Tunnel, follow the
[split DNS rollout guide](../../documents/NETBIRD-SPLIT-DNS-ROLLOUT.md). It defines
pilot groups, shared-writer ownership, private-path authentication, A/AAAA and
mobile checks, rollback, and handoffs for additional stacks.

## Routing peer redundancy

Add redundant routing peers individually to the same Network when you need
separate preferred and standby metrics. With masquerade enabled, a lower metric
keeps one router preferred and a higher metric provides failover. Keep the
resource prefixes and access policies narrow. Verify actual forwarding after
withdrawing the primary routing role, then verify failback. A second online
router alone does not prove its resource path works.

Services on a routing peer's own host address also need the appropriate peer
self-access rules. Scope those rules to the same intended clients and service
ports, such as DNS53. Test both TCP and UDP DNS where applicable and verify that
administrative ports remain denied. Follow the platform-specific local
forwarding requirements in [routing-peer guidance](https://docs.netbird.io/manage/networks/how-routing-peers-work).
Routing redundancy covers the gateway path; it does not replicate hosted apps.
