# Acceptance evidence

Recorded on 2026-12-18 against the deployment from revision
`1a9a1ade1f6ddb578670b316741093607d7230cd`. Live addresses, credentials and
receipts stay outside this public source.

## Requirement map

| Requirement | Source | Evidence |
| --- | --- | --- |
| FR-001 | `stacks/pangolin/` | Strict validation rendered the stack. Preparation copies examples without overwriting. Live files are ignored by `stacks/pangolin/.gitignore`. |
| FR-002 | `config/traefik/traefik_config.example.yml` | Let's Encrypt issued both managed hostnames through TLS-ALPN after their DNS records existed. |
| FR-003 | `config/traefik/dynamic_config.example.yml`, `docker-compose.passthrough.yml` | NetBird answered through the public address over HTTP/2 (200) and on its gRPC path (200) with its own certificate verified. Management and Signal stayed connected. |
| FR-004 | `docker-compose.yml`, `stack.env.example` | Traefik published only the configured address and port. The explicit subnet resolved a Docker address-pool exhaustion. |
| FR-005 | README "Large uploads" | Through the public address, `/v2/` returned the registry's own bearer challenge, the token endpoint returned 200, and an anonymous browser request was redirected to Pangolin login. |
| FR-006 | README "Single sign-on (Authentik)" | Authentik accepted Pangolin's authorize request after the grant type was set, and the owner signed in. |
| FR-007 | README setup | The six Pangolin secrets exist in Infisical, and the server secret matched the live configuration by hash. No value was displayed. |
| FR-008 | Retired stacks, examples, guides | The catalog marks both stacks deprecated and validation passed. Six Prometheus LAN targets were up after the move. |
| FR-009 | `stacks/gotify/docker-compose.forge-fallback.yml` | Rendered with both addresses. From the Gitea container, a forced redirect of the link address to the VPN address returned a healthy response, and the redirect rule's counter increased. |

## Observations

- The first certificate attempts failed with an ACME DNS error because the
  dashboard hostname had no record yet. A Traefik restart after the record was
  created issued the certificate.
- Pangolin's OIDC provider ID determines its redirect URI. The first provider
  received ID 1, which matched the URI registered in Authentik.
- Before cutover, testing through the public address showed that the router still
  forwarded to the NetBird proxy. The registry DNS change waited until the
  resource and its bypass rules existed and had been tested.
- The registry hostname resolves to the local proxy on the workstation, so local
  pushes never cross Pangolin or Cloudflare.

## Backup and recovery (CR-001)

A daily job on the workstation streams the Pangolin stack directory from the
ingress host into the existing Restic repository as its own tagged snapshot.
The database is captured with SQLite's online backup API, so Pangolin keeps
running. Every run dumps the snapshot back and compares the stream hash. It then
extracts into private scratch space and compares every file with a source hash
manifest. Only after that does it check SQLite integrity and per-table row
counts, and it confirms that the ACME store contains certificates. A metric and
a staleness alert report the last success. The first run on 2026-12-18 verified
13 files, 157 tables and both certificates. A separate drill started the pinned
Pangolin image on the restored configuration with no network. It answered
healthy, with the expected users, resource and identity provider. The drill copy
was then deleted.

## Client addresses (CR-003)

The ingress host's connection table showed a phone on a cellular network
connecting to the Pangolin entry point from its carrier address. NetBird
Management then recorded that same carrier address as the phone peer's
connection address, replacing the home address. The NetBird proxy's error log
shows the same pattern before and after cutover: the router's address for
hairpinned LAN clients, and never the Pangolin proxy's container address. The
relay reports every peer as the NetBird proxy's container address, both before
and after cutover, because that proxy terminates relay connections.

## Large registry upload (CR-002)

From the workstation, with the registry hostname pinned to the public address
so the request crossed the router and Pangolin, a 157,296,640-byte layer was
uploaded in a single request. The registry accepted it with HTTP 201 in about
21 seconds, and accepted the config and manifest. Pulling the layer back
through the same path returned the full size with a matching digest. The
throwaway test repository was then deleted; its blobs are released by the
registry's next garbage collection.

## Repointed callback

A Gitea test delivery to the system webhook's new private address returned HTTP
204, which the receiver sends only after the signature check passes. The
receiver then drops test events by design, so no Gotify message was expected.

## Validation

Strict changed-file validation passed: 262 Compose renders and stack and
metadata audits with 0 failures. The documented Mylar standalone-copy test was
excluded because it fails on the base revision too. A `test_actor` failure
reproduces without this change and does not affect the exit status.

## Not verified

An Audiobookshelf delivery to the repointed callback has not been observed yet.
