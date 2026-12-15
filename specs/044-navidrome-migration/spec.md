# Feature Specification: Navidrome host migration

**Created**: 2026-11-13
**Status**: Complete
**Input**: Migrate Navidrome to Grove, move environment secrets to Infisical, and update the image if a newer stable release exists.

## User Scenarios & Testing

### User Story 1 - Preserve music access (Priority: P1)

Existing users continue listening through their current address after the server moves beside its music library.

**Independent Test**: Compare accounts, library identities, playlists and playback before and after migration.

**Acceptance Scenarios**:

1. Given the existing library and user data, when the server moves, then accounts, credentials, playlists, favorites and library associations survive.
2. Given an existing client address, when migration completes, then authenticated audio requests still return the expected media bytes.

### User Story 2 - Manage credentials (Priority: P2)

The operator manages existing integration credentials centrally without changing their values.

**Independent Test**: Verify exact vault read-back and an offline deployment configuration using the private cache.

**Acceptance Scenarios**:

1. Given configured environment secrets, when they move to Infisical, then their values remain unchanged and ordinary environment files no longer contain them.
2. Given an unavailable secrets manager, when deployment configuration is rendered, then the accepted local cache still supplies the credentials.

### User Story 3 - Run a supported release (Priority: P3)

The operator receives the latest compatible stable image available at execution time.

**Independent Test**: Compare the installed release with upstream release evidence and the selected registry digest.

### Edge Cases

- Failed backup or isolated restore blocks cutover.
- Missing music storage blocks deployment without creating a substitute directory.
- Verification failure stops the new writer and restores the prior compatible service.
- No newer stable release means preserving the current release.

## Requirements

### Functional Requirements

- **FR-001**: Verify an app-data-only Restic snapshot and isolated restore before persistent changes.
- **FR-002**: Preserve accounts, password hashes, signing state, settings, playlists, annotations and indexed track identities.
- **FR-003**: Verify the music in place through an inventory and representative full-file hashes. Do not copy music into backups or migration staging.
- **FR-004**: Preserve the existing ingress and internal-client service identity, with any cross-host port bound only to the private transport address.
- **FR-005**: Store unchanged environment credentials in a dedicated Infisical production project and deliver them through an owner-only offline cache.
- **FR-006**: Check upstream stable release and registry identity before selecting an image.
- **FR-007**: Keep the former compatible image, stopped source instance and verified recovery point until acceptance. Remove disposable operation-owned restores and database staging afterward.
- **FR-008**: Preserve recurring application-data backup coverage at the destination using the existing repository, consistent database snapshots and isolated restore checks.

### Key Entities

- Application state: database, artwork, caches, configuration and native authentication state.
- Music library: original audio files and their existing indexed associations.
- Credential bindings: existing integration credentials, their vault records and private cache.

## Success Criteria

- **SC-001**: All baseline account identities, password hashes, playlists and track associations remain present after migration.
- **SC-002**: Database integrity passes and representative authenticated range requests return identical audio bytes through the preserved ingress.
- **SC-003**: All migrated environment credentials match exact vault read-back and render correctly with no online fetch.
- **SC-004**: Baseline media inventory comparisons and representative full-file hashes show preservation, with any concurrent external changes explicitly accounted for.
- **SC-005**: A retained receipt identifies the exact Restic snapshot, image, verification outcomes and cleanup scope.

## Assumptions

- Existing authentication and public/private access policies remain in force.
- Music stays at its current Grove location. Application data uses Grove SSD storage.
- Existing independent stacks remain running.
