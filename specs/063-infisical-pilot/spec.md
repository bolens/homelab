# Feature Specification: Infisical one-app pilot

**Feature Branch**: `codex/infisical-pilot`
**Created**: 2026-11-04
**Status**: Planned
**Input**: Review and fix the existing Infisical stack, then pilot with ConvertX on Grove before migrating other apps.

## User Scenarios & Testing

### User Story 1 - Maintain the secrets service (Priority: P1)

The operator can prepare, validate, access and recover the existing secrets service without losing stored credentials.

**Why this priority**: Other applications cannot adopt an inaccessible secrets service.
**Independent Test**: Repeat preparation on a disposable copy, validate missing configuration and reach the login page.

**Acceptance Scenarios**:

1. **Given** an existing configuration, **When** preparation repeats, **Then** existing values remain unchanged and no containers start.
2. **Given** a protected backup, **When** it is restored in isolation, **Then** database contents and configuration are readable and complete.

### User Story 2 - Deliver one existing secret (Priority: P2)

The operator centrally maintains ConvertX's existing signing secret and delivers it to Grove.

**Why this priority**: One app proves the deployment workflow before expanding scope.
**Independent Test**: Compare the delivered value privately with the running app and check account/data preservation after deployment.

**Acceptance Scenarios**:

1. **Given** an authorized read-only identity, **When** delivery succeeds, **Then** exactly the selected app secret is staged privately without appearing in output.
2. **Given** an unavailable manager or invalid credentials, **When** delivery fails, **Then** the last deployed secret remains usable.
3. **Given** the pilot is complete, **When** the container restarts, **Then** its accounts and signing secret survive without contacting the manager.

### Edge Cases

Missing or malformed secret, rejected TLS, redirects, identity denied, existing output, stale inline environment overriding the secret file, and deployment owned by a different host.

## Requirements

### Functional Requirements

- **FR-001**: Preserve stored secrets, encryption keys, accounts and unrelated configuration.
- **FR-002**: Reject missing required configuration without showing secret values.
- **FR-003**: Keep management access private and require secure transport.
- **FR-004**: Pilot only ConvertX on Grove using its existing signing secret.
- **FR-005**: Give the workload read-only access to a dedicated pilot project.
- **FR-006**: Stage secrets privately and fail without replacing an existing destination.
- **FR-007**: Verify backups before changing a live service, and verify data and behavior afterward.
- **FR-008**: Preserve restart availability while the manager is offline and document rollback.

### Key Entities

- **Secret**: The existing ConvertX signing value.
- **Identity**: A workload principal restricted to reading pilot secrets.
- **Recovery bundle**: Private configuration and persistent state verified before changes.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Repeated preparation preserves every pre-existing configuration value.
- **SC-002**: Failure cases disclose zero secret values and replace zero deployed files.
- **SC-003**: One pilot app retains its existing accounts, files and signing value.
- **SC-004**: The pilot can restart with its last delivered secret while the manager is unavailable.

## Assumptions

The operator regains legitimate account access before creating the pilot identity. No fleet migration or credential rotation is included. Recovery credentials stay outside the manager. The existing deployment on Grove owns the live ConvertX configuration.
