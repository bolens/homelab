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

## Validation

Strict changed-file validation passed: 262 Compose renders and stack and
metadata audits with 0 failures. The documented Mylar standalone-copy test was
excluded because it fails on the base revision too. A `test_actor` failure
reproduces without this change and does not affect the exit status.

## Not verified

CR-001 (Pangolin state backup), CR-002 (a large push from outside the home
network) and CR-003 (client addresses at the NetBird proxy) remain open, as do
the Gitea and Audiobookshelf deliveries to the repointed callback.
