# Feature Specification: Unbound control and monitoring

**Created**: 2026-11-05

**Status**: Verified

**Input**: Enable authenticated control on both Unbound resolvers. Prefer an existing maintained GUI sidecar. Otherwise use the existing Grafana dashboards.

This contract covers the remaining deployment, dashboard and recovery acceptance.
Prototype certificate and exporter tests already exist. This document does not
claim to have preceded those prototypes or backfill previous service maintenance.

## User Scenarios & Testing

### User Story 1 - Preserve DNS during deployment (Priority: P1)

The operator can enable authenticated resolver administration while retaining a
working DNS endpoint throughout the deployment.

**Independent Test**: Check the other endpoint before changing either resolver,
then check valid answers, rejection of bogus DNSSEC data and existing local rewrites.

**Acceptance Scenarios**:

1. Given two working resolvers, when the secondary changes, the primary still answers.
2. Given an updated secondary, when the primary changes, the secondary still answers.
3. Given a failed preservation check, the affected resolver returns to its verified prior state.

### User Story 2 - See both resolvers in Grafana (Priority: P2)

The operator can compare resolver health, query activity, cache effectiveness,
DNSSEC results, recursion time and memory usage in the existing Grafana instance.

**Independent Test**: Both scrape targets are healthy and every dashboard query
returns data or an explicit health failure for the selected resolver.

**Acceptance Scenarios**:

1. Given functioning resolvers, opening the dashboard shows both instances.
2. Given missing exporter statistics, the dashboard indicates an unavailable resolver.

### Edge Cases

- Missing, expired or mismatched control certificates refuse guarded startup.
- Infisical unavailability does not prevent restart using verified local credentials.
- Mutable trust-anchor tracking comments may change. Public DNSKEY records must remain intact.
- Existing users, data sources, dashboards, DNS upstreams, ports and local rewrites remain intact.

## Requirements

### Functional Requirements

- **FR-001**: Both resolvers require certificate authentication for control commands.
- **FR-002**: Control listens only inside the resolver's local network namespace.
- **FR-003**: Store distinct control credentials in Infisical and private local restart caches.
- **FR-004**: Prefer a maintained Docker GUI if one fits the existing deployment. Otherwise provide Grafana dashboards without replacing the resolvers.
- **FR-005**: Restrict metrics publishing to the selected private host interface.
- **FR-006**: Preserve all existing DNS routing, upstream choices, validation, records and AdGuard authentication.
- **FR-007**: Verify isolated recovery copies before each state-changing rollout and restore a failed deployment.
- **FR-008**: Preserve existing monitoring configuration and stored accounts, data sources and dashboards.
- **FR-009**: Provide guarded maintenance commands that verify deployed credentials against local caches before lifecycle changes.

### Key Entities

- Resolver instance: primary or secondary, with its own configuration, trust anchors and control identity.
- Control bundle: matching client/server certificates and private keys for one instance.
- Monitoring target: one resolver's aggregate statistics, with an instance label.

## Success Criteria

- **SC-001**: Both endpoints pass UDP/TCP valid DNSSEC answers, bogus DNSSEC rejection and existing local rewrite checks after deployment.
- **SC-002**: Authenticated control succeeds on both instances and clients without certificates fail.
- **SC-003**: Both instances appear healthy in monitoring and dashboard queries return series for both.
- **SC-004**: Existing DNSKEY records, AdGuard account hashes and monitoring records remain present.
- **SC-005**: Guarded restart checks succeed without fetching from Infisical.

## Assumptions

The GUI search found an actively updated host-installed PHP interface and older
abandoned GUIs, but no suitable maintained Docker sidecar. The chosen fallback is
the existing Grafana with the maintained Let's Encrypt Unbound exporter. No new
public ingress or configuration editing GUI is required.
