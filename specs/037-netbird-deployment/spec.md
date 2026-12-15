# Feature Specification: NetBird deployment

**Created**: 2026-11-06

**Status**: Deployed, with manual owner checks

**Input**: Deploy the latest stable NetBird with public hostname, Caddy ingress,
Cloudflare access where compatible, and secrets stored in Infisical. Full native
client functionality takes precedence over using an HTTP tunnel.

## User Scenarios & Testing

### User Story 1 - Reach the control plane (Priority: P1)

The operator opens the dashboard and native clients reach management and signal.

**Independent Test**: Verify trusted HTTPS, discovery, and native client RPCs.

**Acceptance Scenarios**:

1. **Given** a public endpoint, **When** the operator opens it, **Then** the
   dashboard and identity discovery use the same HTTPS origin.
2. **Given** a native client, **When** it contacts management and signal,
   **Then** both protocols reach their corresponding backend.

### User Story 2 - Preserve keys and maintain releases (Priority: P2)

The operator can restart the service without contacting the secrets manager and
can recover its keys and application state before a future upgrade.

**Independent Test**: Compare exact secret read-back and cached configuration,
verify release identities, and restore a recorded recovery point.

**Acceptance Scenarios**:

1. **Given** stored keys, **When** the service restarts, **Then** it retains those
   keys and existing records without a synchronous secrets-manager dependency.

### Edge Cases

- Public HTTP tunnels do not support native client control-plane RPCs.
- A missing configuration file must fail rather than create a directory.
- Existing operator configuration and unrelated services must survive preparation.
- STUN cannot use a proxied HTTP hostname as its UDP endpoint.
- First-admin enrollment requires protection before public exposure.

## Requirements

### Functional Requirements

- **FR-001**: Use the latest stable server and dashboard releases at deployment.
- **FR-002**: Provide dashboard, identity, management, signal, relay and STUN access.
- **FR-003**: Store generated keys in the existing secrets manager and verify exact
  read-back before adopting them in owner-only local configuration.
- **FR-004**: Preserve startup independence, app state, unrelated ingress and work.
- **FR-005**: Verify a Restic recovery point before changing existing configuration.
- **FR-006**: Keep public examples portable and free of runtime credentials.

### Key Entities

- Deployment: immutable image identities, public endpoint, persistence and ingress.
- Keys: relay authentication and datastore encryption, retained with recovery state.
- Recovery point: actual snapshot ID, covered paths, isolated restore verification.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Dashboard and identity discovery succeed with trusted HTTPS.
- **SC-002**: Native management and signal protocol probes succeed from the intended path.
- **SC-003**: All generated keys match their stored and deployed values exactly.
- **SC-004**: Restart retains keys and records, with no secrets-manager fetch.
- **SC-005**: Required repository checks pass or report explicit existing failures.

## Assumptions

- Existing Caddy, Cloudflare and Infisical accounts remain the owners of shared access.
- Direct public ingress or a public server is needed for full native functionality.
- The operator selected Grove and explicitly approved scoped TCP 443 and UDP 3478 forwarding.

## Scope additions during deployment

- Keep permanent Bamboo and Grove agents connected alongside Tailscale, with
  a separate IPv4 allocation and preserved DNS ownership.
- Resolve the observed browser DNS failure and verify the sign-in page.
- Enable NetBird-native host SSH on Bamboo and Grove with owner authentication
  and local-user mappings. Household onboarding was deferred at operator request.
- Assess private Harbor builds for requested Enterprise controls: peer approval,
  traffic events/kernel reporting, identity-provider synchronization, event
  streaming, and MDM/EDR integrations. A UI switch is insufficient evidence of
  functioning backend enforcement or event delivery. Preserve vendor status
  separately from any locally implemented capability and record missing modules.
- Preserve the existing private-image build/update contract: immutable source
  and runtime pins, guarded patches, native tests, private project verification,
  anonymous pull denial, real registry digest and state-tested rollback.
