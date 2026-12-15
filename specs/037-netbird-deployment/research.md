# Research

## Releases

Latest stable releases checked against the official GitHub release APIs on
2026-11-06: server v0.82.0 and dashboard v2.96.0. Pulled explicit tags and recorded
registry digests in Compose. No floating latest deployment.

## Native transport

Decision: require directly reachable HTTPS control-plane ingress.
Rationale: the v0.82.0 native dialer uses ordinary TLS gRPC. Only JS/WASM uses
WebSocket control-plane transport. Cloudflare public hostname tunnels do not
support gRPC. Dashboard availability alone is insufficient acceptance evidence.
Alternative: a public VPS hosting NetBird if home ingress is unavailable.

Sources:

- [Native dialer](https://github.com/netbirdio/netbird/blob/v0.82.0/client/grpc/dialer_generic.go)
- [Browser dialer](https://github.com/netbirdio/netbird/blob/v0.82.0/client/grpc/dialer_js.go)
- [Cloudflare gRPC limitation](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/use-cases/grpc/)
- [Caddy routing](https://docs.netbird.io/selfhosted/external-reverse-proxy)

## Secrets

Decision: dedicated project, production environment, two generated server keys.
Keep an owner-only last-known-good configuration so restart does not require
Infisical or Caddy. Refuse incomplete or malformed secret exports and overwrite.

## Bootstrap password contract

Server 0.82.0 maps `auth.owner.password` directly to a bcrypt hash. Its example
uses an ambiguous plaintext-looking placeholder. A plaintext value caused a
reproduced login failure, confirmed by the bcrypt parsing error. Hash the unchanged
Infisical credential before seeding. Login then passed, and the owner stanza was
removed to preserve future password changes. Source: `combined/cmd/config.go`,
`management/server/idp/embedded.go`, `idp/dex/provider.go` at v0.82.0.

## Peer zone and control-plane DNS

Client0.82.0 caches management A/AAAA records by query type. A NODATA family
evicts that cache entry. Without an AAAA cache entry the query continues through
the handler chain. An authoritative peer zone at the same hostname then answers
NXDOMAIN, shadowing the normal upstream NODATA response. A nested peer zone
avoids the collision without duplicate WAN addresses or client patches.
The managed acceptance peer verified both address families after that change.

Sources: [management cache](https://github.com/netbirdio/netbird/blob/v0.82.0/client/internal/dns/mgmt/mgmt.go),
[local resolver](https://github.com/netbirdio/netbird/blob/v0.82.0/client/internal/dns/local/local.go).

Kernel accounting is enabled only during the first conntrack Start call.
Changing counters while the tracker is already started returns early. Restart
the client after enabling counters. Container clients declare the namespaced
accounting sysctl rather than requiring writable host procfs. TCP counters
arrive on conntrack destruction, so short-lived verification must allow the
normal expiry window. Source: [conntrack implementation](https://github.com/netbirdio/netbird/blob/v0.82.0/client/internal/netflow/conntrack/conntrack.go).
