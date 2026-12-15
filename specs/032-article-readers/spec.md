# Feature Specification: Article readers

**Feature Branch**: existing shared checkout, scoped new stack paths

**Created**: 2026-11-05

**Status**: Implemented and verified

**Input**: Implement Ladder and Marreta for comparison, reuse shared FlareSolverr, keep secrets in Infisical, protect access with Authentik, and configure both service hostnames through existing ingress.

## User Scenarios & Testing

### User Story 1 - Try Ladder (Priority: P1)

The operator opens Ladder, authenticates through the existing identity provider, and submits an article URL.

**Why this priority**: Provides the smaller independent option first.

**Independent Test**: Authenticated entry shows the URL form and a public test article can be retrieved. Anonymous entry requires authentication.

**Acceptance Scenarios**:

1. **Given** the shared challenge service is healthy, **When** Ladder starts, **Then** it uses that service without creating a duplicate.
2. **Given** an anonymous visitor, **When** they open the hostname, **Then** authentication is required before article fetching.

### User Story 2 - Try Marreta (Priority: P1)

The operator independently opens Marreta, authenticates, and compares article extraction and caching.

**Why this priority**: Both candidates are requested for evaluation.

**Independent Test**: Authenticated entry works, the local administration account can sign in, and saved application state survives recreation.

**Acceptance Scenarios**:

1. **Given** application secrets are stored in the secret manager, **When** the service starts, **Then** it uses a private staged copy and retains its application key.
2. **Given** a working instance, **When** its container is recreated, **Then** settings and cached state remain readable.

### User Story 3 - Maintain both examples (Priority: P2)

A different operator can deploy either portable stack without adopting private host configuration.

**Independent Test**: Public examples validate with synthetic values, repeated preparation preserves existing files, and generated discovery lists both stacks.

**Acceptance Scenarios**:

1. **Given** example files, **When** preparation runs twice in isolation, **Then** existing values survive and no container starts.
2. **Given** the deployed hostnames, **When** an anonymous client accesses either route, **Then** identity protection applies to the entire application.

### Edge Cases

- A hard paywall never supplies the full article: report retrieval failure without promising universal access.
- The secret manager is unavailable: existing staged secrets remain usable and are never replaced with empty values.
- Challenge solving or browser rendering fails: preserve existing services and expose the failure.
- An ingress or identity object already exists: inspect and preserve it rather than overwrite it.

## Requirements

### Functional Requirements

- **FR-001**: Both applications MUST be independently deployable and reachable at their selected service hostnames.
- **FR-002**: Ladder MUST reuse the existing shared challenge solver when available.
- **FR-003**: Marreta MUST retain application state and use its compatible browser dependency privately.
- **FR-004**: Runtime secrets MUST originate from Infisical and remain absent from public files and diagnostics.
- **FR-005**: Both hostnames MUST require Authentik authentication, using proxy authentication when native SSO is unavailable.
- **FR-006**: Changes MUST preserve unrelated configuration, identity objects and service data, with verified recovery copies before shared changes.
- **FR-007**: Preparation MUST be idempotent, preserve operator configuration and never start services.
- **FR-008**: Generated discovery MUST list both applications from their owning source files.
- **FR-009**: The deployed reader hostnames MUST also require Cloudflare Access through the existing trusted-owner policy, preserving Authentik as the inner gate. Added by the explicit operational follow-up.

### Key Entities

- **Reader deployment**: Name, release, hostname, dependency and health state.
- **Application secret**: Managed key and private deployed copy, preserved during recreation.
- **Access configuration**: Application identity, authorized users, ingress route and DNS record.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Both hostnames reach their intended application after authentication.
- **SC-002**: Anonymous requests cannot reach either reader or its fetching endpoints.
- **SC-003**: Both public stack examples pass configuration and preparation validation.
- **SC-004**: Marreta state remains readable after one controlled recreation.
- **SC-005**: Existing shared-service configuration is preserved except for the two required additions.

## Assumptions

- The spelling `laderr` refers to Ladder, with service name `ladder`.
- The existing deployment host and shared ingress/identity services are reused.
- Marreta administration retains its separate local login when native SSO is unsupported.
- Publisher-specific extraction success is variable and is not universal access acceptance.
