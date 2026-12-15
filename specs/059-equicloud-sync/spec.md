# Feature Specification: Private Equicord settings sync

**Created**: 2026-11-24
**Status**: In progress
**Input**: Host Equicord settings sync on grove at the requested HTTPS hostname, following existing stack conventions and using Infisical for environment secrets.

## User Scenarios & Testing

### User Story 1 - Sync personal settings (Priority: P1)
An allowed Discord account authorizes the private backend and synchronizes settings between Equicord clients.

**Independent Test**: Authorize, upload a disposable setting, retrieve it on another client, then remove it.

**Acceptance Scenarios**:
1. Given an allowed account, authorization succeeds and settings survive a service restart.
2. Given an unauthorized account or missing token, private settings are inaccessible.

### User Story 2 - Recover and maintain service (Priority: P2)
The operator can recreate the service from its accepted local secret cache without depending on Infisical availability.

**Independent Test**: Render the deployment from cached credentials without a secret-manager request.

**Acceptance Scenarios**:
1. Preparation twice preserves existing runtime configuration and never starts services.
2. Missing credentials fail closed; a failed refresh preserves the accepted cache.

### Edge Cases
- Empty account allowlist refuses authentication; open registration stays disabled.
- Database failure fails readiness rather than returning an empty success response.
- Unapproved web origins receive no CORS permission.
- A fresh installation has no prior application data; existing ingress must remain unchanged.

## Requirements

### Functional Requirements
- FR-001: Provide the current Equicord-compatible backend at the requested HTTPS hostname on grove.
- FR-002: Restrict access to explicitly allowed Discord accounts using native authorization.
- FR-003: Keep canonical credentials in a dedicated Infisical production project and provide an owner-only offline cache.
- FR-004: Publish no host application or database ports and isolate persistent database traffic from ingress.
- FR-005: Provide portable public examples, preserved preparation, ingress configuration, metadata and documentation.
- FR-006: Preserve existing services and data; verify recovery points before modifying existing shared configuration.
- FR-007: Distinguish server health, authorization checks and manual two-client sync evidence.

### Key Entities
- Authorized account: Discord user ID permitted to synchronize private settings.
- Settings: account-owned synchronized records, stored persistently.
- Credential cache: private delivery copy of canonical manager values.

## Success Criteria
- SC-001: HTTPS readiness reports database-backed success and unauthenticated settings access is rejected.
- SC-002: An allowed user can synchronize a disposable change across two clients and retain it after restart.
- SC-003: Public artifacts contain no credentials or private deployment configuration.
- SC-004: Existing routes retain their recorded behavior after deployment.

## Assumptions
- The operator supplies Discord OAuth credentials and account IDs.
- Native Discord authentication must work without an extra interactive proxy login.
- This is a fresh service, with no existing EquiCloud data to migrate.
