# Feature Specification: Deemix deployment

**Created**: 2026-11-13
**Status**: Accepted for implementation
**Input**: Deploy Deemix through existing Caddy and Cloudflare Tunnel; manage secrets in Infisical; use the requested Unraid download directory.

## User Scenarios & Testing

### User Story 1 - Open Deemix securely (Priority: P1)

The owner opens the requested HTTPS hostname and authenticates before reaching Deemix.

**Independent Test**: Anonymous requests are redirected to the owner SSO form; authenticated requests return the Deemix interface.

**Acceptance Scenarios**:

1. Given no authentication, opening the hostname denies application access.
2. Given valid credentials, opening the hostname returns the interface and its assets.

### User Story 2 - Preserve downloads and configuration (Priority: P1)

The owner logs into Deezer and saves downloads on the requested storage.

**Independent Test**: Verify persistent mounts and write access without downloading copyrighted material.

**Acceptance Scenarios**:

1. Given the mounted Unraid share, container writes reach the dedicated download directory.
2. Given missing download storage, preparation fails without creating replacement parents.
3. Given existing configuration, repeated preparation preserves its bytes.

### Edge Cases

- Unavailable media storage blocks deployment.
- Unavailable Infisical does not prevent an offline restart using accepted native credential state.
- An owner-provided session may expire; failed fetches must preserve the native restart cache. Music downloads require an account-specific owner check.

## Requirements

- FR-001: Provide the requested HTTPS hostname through existing ingress.
- FR-002: Require authentication on every proxy route, including WebSocket requests; direct origin and local aliases must deny access.
- FR-003: Keep any required secrets in Infisical. Reuse the existing Homelab owners Access policy for browser authentication.
- FR-004: Persist settings separately from media; never change unrelated media ownership.
- FR-005: Preserve all existing ingress routes and unrelated repository changes.
- FR-006: Keep complete portable stack contracts and regenerate catalog/topology output.

## Success Criteria

- SC-001: Anonymous access is denied and authenticated access returns the interface.
- SC-002: Settings survive container recreation and downloads use the requested directory.
- SC-003: The final deployment requires no new password or secret environment variables, and tracked examples contain no secrets.
- SC-004: Focused validation and the repository gate complete with skips and failures recorded accurately.

## Assumptions

- Use the host already running Caddy and the media download mount.
- Use Cloudflare Access with the existing Homelab owners policy, as requested. Deny direct origin and local routes to prevent bypass.
- The owner supplies DEEMIX_ARL in Infisical. Stage it into native login.json and verify login without exposing the token.
