# Feature Specification: P2P container migration

**Feature Branch**: `codex/p2p-container-migration`
**Created**: 2026-11-07
**Status**: Approved scope, implementation pending
**Input**: Migrate IPFS, Java I2P, i2pd and Freenet to containers, retaining desktop hardware services and printing natively. Preserve private hostname access, allow selected containers to consume P2P services, keep background priority low, update where needed and escrow all migration secrets in Infisical.

## User Scenarios & Testing

### User Story 1 - Preserve existing nodes (Priority: P1)
The owner continues using the same four nodes, content and identities after migration.
**Independent Test**: Compare identity fingerprints and retained records before and after each cutover.
**Acceptance Scenarios**:
1. Given a native node, when migrated, then identity keys and user data remain intact.
2. Given a failed cutover, when rolled back, then the prior native service resumes with its verified recovery point.

### User Story 2 - Retain controlled access (Priority: P1)
The owner opens existing hostnames while selected applications can use private P2P endpoints.
**Independent Test**: Check protected hostname behavior and a private consumer request.
**Acceptance Scenarios**:
1. Given an unauthenticated visitor, when opening a panel, then existing owner authentication remains required.
2. Given an admitted application, when connecting privately, then required proxy/API functionality is available without exposing host administration publicly.

### User Story 3 - Maintain services (Priority: P2)
The owner can update services, retrieve secrets and continue foreground work without P2P taking priority.
**Independent Test**: Verify version receipts, secret readback and relative scheduling priorities.
**Acceptance Scenarios**:
1. Given recoverable and unknown credentials, when escrowed, then known values match and unknown password fields carry explicit fill-in markers and instructions.
2. Given CPU or storage contention, when P2P work runs, then it has lower scheduling priority while retaining normal features.

### Edge Cases
- Old and new writers must never run against the same persistent state concurrently.
- An upgrade may change on-disk formats; rollback must restore compatible metadata with the previous binary.
- A native desktop plugin may try to restart a migrated service; prevent duplicate native startup.
- Payloads remain in place and are hashed rather than cloned into backup trees.
- Freenet self-updates its persistent binary independently of its base image.

## Requirements
### Functional Requirements
- **FR-001**: Preserve the four node identities, configured tunnels, pins, delegates, credentials and stored payloads.
- **FR-002**: Verify an application-consistent Restic snapshot and isolated restore before each cutover.
- **FR-003**: Preserve existing hostname URLs and owner authentication, including the existing Cloudflare owner group.
- **FR-004**: Keep administrative listeners loopback-only on the host; admit container clients deliberately.
- **FR-005**: Keep CUPS, Sunshine, GoXLR and CoolerControl native.
- **FR-006**: Apply lower scheduling priority without disabling functionality or hard bandwidth throttling.
- **FR-007**: Store all migrated-stack secret values in Infisical; public examples contain no secrets and unknown native passwords have explicit fill-in placeholders.
- **FR-008**: Record and verify installed versions and update only services with a supported newer release.
- **FR-009**: Provide repeatable startup, update, backup and rollback instructions.

### Key Entities
- Node: identity, configuration, operational metadata and payloads.
- Recovery receipt: actual snapshot, restore coverage, fingerprints and prior runtime.
- Secret record: application, key name, source, recoverability and verified value.

## Success Criteria
### Measurable Outcomes
- **SC-001**: All four node identity fingerprints match their pre-migration values.
- **SC-002**: All four existing panels remain reachable through their authenticated hostnames.
- **SC-003**: Stored payload inventories remain unchanged across stopped-writer cutover.
- **SC-004**: Every identified migration secret has an exactly verified vault entry; missing plaintext passwords have explicit placeholders.
- **SC-005**: Each migrated node has a verified recovery path and lower relative CPU/I/O priority.

## Assumptions
- Existing hostnames, access groups and native credentials remain authoritative.
- Only explicitly admitted containers receive private network or socket access.
- No unrelated system upgrade or hardware access migration is requested.

## Added scope

Retain the native Yggdrasil router and expose an allowlisted read-only status frontend behind the same owner policies. Preserve its identity, routes and private key escrow. All five password placeholders were later filled by the owner and checked for presence without printing values or attempting logins.
