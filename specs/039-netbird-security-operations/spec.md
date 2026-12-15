# Feature Specification: NetBird security operations

**Feature Branch**: Existing shared checkout; no branch switch

**Created**: 2026-11-06

**Status**: Implemented with documented manual credential-renewal and recovery-owner MFA steps

**Input**: Implement the recommended administrator MFA preparation, security-event
alerts, VPN-path tests, stronger administrative device posture, credential
lifecycle and recovery drill for the existing deployment.

## User Scenarios & Testing

### User Story 1 - Detect security and connectivity problems (Priority: P1)

An administrator receives actionable security and availability alerts through the
existing alert destinations without exposing credentials or replaying old events.

**Independent Test**: Inject isolated event fixtures and failed network checks;
verify alert expressions, routing and recovery without external test messages.

**Acceptance Scenarios**:

1. Given a new approval request or administrator/policy change, when monitoring
   polls successfully, then a categorized alert becomes eligible within five minutes.
2. Given a restricted monitoring device, when private DNS or application HTTPS
   fails, then monitoring reports the actual path failure separately from API health.
3. Given existing historical events, when monitoring first starts, then no old
   security notifications are emitted.

### User Story 2 - Maintain safe administrative access (Priority: P1)

Administrators use suitable devices and can enroll a second factor while keeping
an independent recovery path and existing persistent SSH access.

**Independent Test**: Verify current administrative devices pass the proposed
posture baseline and an incompatible fixture fails; identify the actual MFA
state and prepare the user enrollment flow without generating their factor.

**Acceptance Scenarios**:

1. Given a supported administrative device, when posture is applied, then both
   existing SSH directions remain available and mobile application access persists.
2. Given a device below the administrative OS baseline, then administrative
   access is refused without widening another policy.
3. Given an MFA enrollment step requiring a personal authenticator, then the
   administrator completes that step and recovery material is protected.

### User Story 3 - Recover credentials and services (Priority: P2)

Operators can identify expiring/unused credentials, renew monitoring access and
recover through an independent network using verified application backups.

**Independent Test**: Exercise replacement credentials with unchanged read-only
permissions and an isolated restore; verify the independent access route.

**Acceptance Scenarios**:

1. Given a monitoring credential replacement, then the secret store and protected
   cache agree and monitoring continues without broader privileges.
2. Given an unavailable VPN control plane, then independent access reaches the
   recovery host and a compatible isolated restore passes integrity checks.

### Edge Cases

- Monitoring must distinguish authorization failures, stale metrics and failed paths.
- Restarting a poller must not replay historical security events.
- Unsupported mobile posture types must not be applied to mobile application policies.
- Rotation failure must leave the working credential intact; rollback remains possible.
- Coordinate lifecycle actions with the separate active routing-failover operation.

## Requirements

### Functional Requirements

- **FR-001**: Categorize approval, administrator and access-policy changes for existing alerts.
- **FR-002**: Test private DNS and authenticated-TLS application reachability from a restricted VPN peer.
- **FR-003**: Keep monitoring peers outside administrative and exit-client access groups.
- **FR-004**: Apply a supported OS baseline to administrative policies only.
- **FR-005**: Prepare MFA enrollment and require the human to register their own factor.
- **FR-006**: Inventory enrollment and API credentials and verify replacement before retirement.
- **FR-007**: Preserve Infisical project separation, current identities, SSH and independent recovery.
- **FR-008**: Use verified existing Restic recovery points and retain evidence of isolated restoration.

### Key Entities

- Security event: category, observation time and processing watermark.
- Monitoring peer: restricted identity, path checks and current health.
- Credential: owner, role, expiry, secret-store reference and protected runtime cache.
- Recovery point: covered application state, compatible image and verification result.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All permanent existing peers retain their identities and intended access.
- **SC-002**: New security events and failed path checks become alertable within five minutes.
- **SC-003**: Monitor access cannot perform administrative writes or reach SSH endpoints.
- **SC-004**: Successful monitoring credential replacement preserves read access and denies writes.
- **SC-005**: Restore verification preserves all recorded application tables and content.
- **SC-006**: MFA enrollment status and any required human step are reported accurately.

## Assumptions

- Existing monitoring, alerting, secret storage and recovery services remain the owners.
- No household onboarding, geo-based access restrictions or automatic application upgrades.
- Personal MFA enrollment cannot be completed by the agent on the user's behalf.
