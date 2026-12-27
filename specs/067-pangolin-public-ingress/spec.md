# Feature specification: Pangolin public ingress after the Tailscale retirement

**Feature branch**: `chore/retire-tailscale-headscale`
**Created**: 2026-12-18
**Status**: Retrospective baseline
**Inspected revision**: `1a9a1ade1f6ddb578670b316741093607d7230cd` (base `a6d88b5c`)
**Input**: The owner asked to finish retiring Headscale and tailscale-exporter, move
fully to NetBird, and set up Pangolin for stacks that fit it, starting with Harbor,
whose image pushes above 100 MB fail behind Cloudflare. The owner later asked for
Authentik as Pangolin's login provider and for this specification.

This specification records the change after it was implemented and deployed. It
does not claim that the work followed Spec Kit. Requirements are mapped to source
and evidence in [evidence.md](evidence.md). Observed behavior is kept separate from
the corrective requirements that remain open.

## User scenarios and testing

### User story 1: Push large images to the registry from anywhere (P1)

The owner pushes container images larger than 100 MB to Harbor from outside the
home network, without Cloudflare's request-body limit.

**Independent test**: Resolve the registry hostname to the public address, check
that `/v2/` returns the registry's own bearer challenge and the token endpoint
answers, then push an image layer larger than 100 MB.

**Acceptance scenarios**:

1. Given the registry hostname, when a client calls `/v2`, `/v2/*` or
   `/service/token`, then Pangolin passes the request to the registry without its
   own login and the registry enforces its own credentials.
2. Given a browser request to the registry web UI, when the visitor has no
   Pangolin session, then the visitor is redirected to Pangolin login.
3. Given a large blob upload, when it takes minutes, then the entrypoint does not
   cut it off and no proxy enforces a request-size limit.

### User story 2: Keep the NetBird control plane intact (P1)

NetBird clients keep connecting after Pangolin takes over public port 443.

**Independent test**: Through the public address, request the NetBird hostname
over HTTP/2 and its gRPC management path, and check the presented certificate and
peer status.

**Acceptance scenarios**:

1. Given the NetBird hostname, when Pangolin's Traefik receives the TLS
   connection, then it forwards it unterminated by SNI to the existing NetBird
   proxy.
2. Given the NetBird proxy's own ACME renewal, when Let's Encrypt validates with
   TLS-ALPN, then the challenge reaches the NetBird proxy.
3. Given passed-through connections, when the NetBird proxy reads the client
   address, then it accepts PROXY protocol only from Traefik's network.

### User story 3: Sign in to protected resources with Authentik (P2)

The owner uses the existing Authentik identity for Pangolin and resources behind
it, and keeps a local break-glass administrator.

**Independent test**: Start Pangolin's OIDC flow, confirm Authentik's authorize
endpoint accepts the request, and complete an owner sign-in.

**Acceptance scenarios**:

1. Given an Authentik user who was not added to Pangolin in advance, when that
   user signs in, then Pangolin grants no organization access.
2. Given the owner's pre-added identity, when the owner signs in through
   Authentik, then the owner reaches the organization with the Admin role.

### User story 4: Remove retired mesh paths without losing function (P2)

Repository examples and private callbacks stop depending on Tailscale,
Headscale, tailscale-exporter or Cloudflare Mesh.

**Independent test**: Check stack metadata, examples and generated catalogs for
retired services and paths, and render the private callback overlays.

**Acceptance scenarios**:

1. Given the retired Headscale and tailscale-exporter stacks, when the catalog is
   generated, then both are marked deprecated with NetBird named for new
   installations.
2. Given a private callback reached over a dedicated link with a VPN fallback,
   when traffic is redirected to the VPN address, then the callback still
   answers.

### Edge cases

- Docker's default address pools can be exhausted on the ingress host. The
  Pangolin network needs an explicit, non-overlapping subnet.
- ACME issuance fails while a hostname has no public DNS record or still points
  at Cloudflare. Issuance must be retried after DNS changes.
- An Authentik provider created outside its admin UI can lack the
  `authorization_code` grant and is then rejected as malformed.
- A passthrough hostname must not also exist as a Pangolin resource.
- LAN clients that resolve the registry to the local proxy do not exercise the
  public path.

## Requirements

### Functional requirements

- **FR-001**: Provide a portable `pangolin` stack contract: Compose, environment
  example, metadata, preparation and README, with live configuration created only
  from examples and never overwritten.
- **FR-002**: Terminate TLS only for hostnames that Pangolin manages, using
  TLS-ALPN-01 without port 80 or a DNS API token.
- **FR-003**: Pass other configured hostnames through by SNI with PROXY protocol
  v2, and let the backend complete its own TLS-ALPN renewals.
- **FR-004**: Publish only the configured bind address and port, on IPv4 only,
  and require an explicit network subnet setting.
- **FR-005**: For registry resources, bypass Pangolin login only on `/v2`,
  `/v2/*` and `/service/token`. Keep the web UI behind login, and add no body
  limit or buffering middleware.
- **FR-006**: Support Authentik as an OIDC provider with manual provisioning and a
  single strict redirect URI, and document the grant-type pitfall.
- **FR-007**: Keep runtime secrets out of source. Store the server secret, setup
  token, administrator credentials and OIDC client credentials in the stack's
  Infisical project, with readback, without displaying them.
- **FR-008**: Mark Headscale and tailscale-exporter deprecated and remove their
  monitoring, ingress and local-host examples. Update topology and recovery
  guidance to NetBird and the dedicated LAN link.
- **FR-009**: Allow the Gotify forge callback to publish on a second private
  fallback address through an optional overlay.

### Corrective requirements (open)

- **CR-001** (resolved 2026-12-18): Cover the live Pangolin `config/` directory
  (SQLite database, `config.yml`, keys and `acme.json`) on the ingress host with
  a verified backup and restore.
- **CR-002** (resolved 2026-12-18): Verify a push larger than 100 MB from outside the home network.
- **CR-003** (resolved 2026-12-18): Verify that the NetBird proxy records real client addresses through
  PROXY protocol.

### Key entities

- **Passthrough route**: hostname, backend address and PROXY protocol version.
- **Resource**: public hostname, target, upstream Host header and TLS server name,
  and bypass rules.
- **Identity provider**: client ID, client secret, authorize and token URLs,
  identifier claim, provisioning mode and pre-added users.

## Success criteria

- **SC-001**: The registry answers through Pangolin with its own bearer challenge,
  and its web UI redirects anonymous browsers to Pangolin login.
- **SC-002**: NetBird answers through the public address with its own valid
  certificate over HTTP/2 and gRPC, and peers stay connected.
- **SC-003**: Pangolin issues its own and the registry's certificates without a
  DNS token.
- **SC-004**: The owner signs in through Authentik, and unlisted identities get no
  access.
- **SC-005**: Strict repository validation passes for the changed stacks, apart
  from documented failures that also occur without this change.

## Assumptions

Pangolin Community Edition runs without Gerbil and supports Local sites only,
which fits a single ingress host on the LAN. Cloudflare Tunnel keeps serving the
other hostnames until they are moved. The registry runs behind an existing local
reverse proxy that serves it with a valid certificate.
