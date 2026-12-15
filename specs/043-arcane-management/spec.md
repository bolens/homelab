# Feature Specification: Arcane management

**Created**: 2026-11-13
**Status**: Accepted and verified
**Input**: Set up Arcane for the local and remote Docker hosts, store secrets in Infisical, provide the requested Caddy and Cloudflare hostname, and retire Portainer.

## User Scenarios & Testing

### User Story 1 - Manage both hosts (Priority: P1)

The owner signs into one management interface and views containers on each host.

**Independent Test**: Authenticate and compare both environment inventories with their host inventories.

**Acceptance Scenarios**:

1. Given valid owner credentials, both environments show their actual containers.
2. Given no credentials, container management is denied.

### User Story 2 - Retire the old manager (Priority: P2)

The owner uses Arcane while the former manager and agent remain stopped and recoverable.

**Independent Test**: Verify the former components are stopped with automatic restart disabled, and their configuration and data can be recovered.

**Acceptance Scenarios**:

1. Given both Arcane environments verified, stop only the old management components.
2. Given a rollback, restore the previous management configuration without changing application containers or volumes.

### Edge Cases

- Infisical outages preserve accepted offline startup caches.
- Agent disconnects are visible and do not modify managed applications.
- Failed backup or restore verification blocks retirement.
- Existing repository edits and ingress routes remain intact.

## Requirements

- FR-001: Provide the exact operator-requested HTTPS hostname through existing ingress.
- FR-002: Require authentication for management and replace default credentials before publication.
- FR-003: Store encryption, administrator and pairing credentials in a dedicated Infisical project and verify exact read-back.
- FR-004: Connect both hosts and verify container inventory without changing their workloads.
- FR-005: Retain verified Restic recovery points and old management data.
- FR-007: Disable former manager/agent checks while retaining monitoring history, and verify replacement manager and agent health checks in the existing monitoring systems.
- FR-006: Follow existing portable stack contracts, preparation, resource limits and generated documentation patterns.

## Key Entities

- Environment: one managed Docker host and its connection status.
- Credential: a canonical vault value with a restricted offline runtime consumer.
- Recovery point: verified configuration and application data for rollback.

## Success Criteria

- SC-001: Both host inventories match the authenticated management interface.
- SC-002: Anonymous management requests are denied and valid owner login succeeds.
- SC-003: All introduced secrets have exact vault read-back and survive an offline recreation.
- SC-004: Both former management components are stopped with automatic restart disabled.
- SC-005: Focused checks and the repository validator pass, with skipped coverage recorded.

## Assumptions

- Use the existing local Caddy host for the manager and an outbound agent on the remote host.
- Preserve native application authentication and existing ingress policy.
- Keep old management volumes and snapshots for rollback. Do not adopt, recreate or update unrelated application stacks.

## Follow-up automation contract

Requested after migration acceptance: include upstream version-tagged applications as well as floating tags, with eight hours from first detection before installation. Keep repository pins under Dependabot. Exclude custom-built images from installation while retaining upstream update visibility for patch/rebuild work. Enable bounded auto-heal and useful non-destructive housekeeping. Preserve existing exclusions, manually stopped services, recovery data and owning source configurations. Live digest-to-tag transitions require verified app-data recovery and current-image preservation before recreation.

The owner additionally requested image-only pruning roughly every four days. Use an age threshold for unused images and preserve stopped containers, volumes, networks and build caches. The owner approved live version-tag management while keeping repository pins under Dependabot. Custom-built image cohorts and patched extensions remain manual-install, with upstream reporting.


## Remaining inventory acceptance

The owner requested completion of all 93 remaining inventory entries. Every
entry needs a recorded disposition: an adopted upstream application or a
proven custom rebuild excluded from automatic replacement. Accepted upstream
applications must have mutable live references, readable private sources,
`auto` version policy, an eight-hour delay and an effective pull policy that
allows updates. Repository pins remain unchanged.

Preservation checks cover the current image, environment, resource limits, GPU
requests, ports, mounts, static network addresses, DNS aliases and application
records. Each data transition requires a verified existing Restic recovery point
and a compatible isolated restore. Existing operational guards and manually
stopped services stay excluded. Final verification must prove source adoption
and effective update eligibility rather than relying on inventory visibility or
an enabled scheduler alone.

## v3 upgrade follow-up, 2026-11-15

The owner requested the remaining manager and agent upgrade to v3.0.0, including
its environment-name migration and matching Infisical delivery where required.
Preserve both encryption keys, the existing agent token, administrator identity,
all 81 managed project sources and their update policies. Both environments must
return online with matching native inventories. Existing eight-hour update delay,
custom-image exclusions, bounded auto-heal and pruning intent must survive the
six-field to five-field cron migration. Do not deploy unrelated applications.

Acceptance requires a current Restic recovery point for both native data stores
and deployment inputs, isolated SQLite and candidate-startup verification, native
login, project-source equality and effective automation checks. Keep stable
Infisical role keys when an output-name mapping can deliver the new runtime names
without credential rotation. Retain the old compatible image and state for
rollback, then clean only operation-owned restore and review artifacts.
