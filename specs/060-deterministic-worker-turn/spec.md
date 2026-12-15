# Feature Specification: Deterministic worker handoff

**Feature Branch**: `codex/dispatcharr-plex-setup`
**Created**: 2026-11-29
**Status**: Complete for restricted recurring scope
**Input**: User description: "get my mylar3 worker stack working again", verify Wanted/DDL progress, then "make it deterministic".

## User Scenarios & Testing

### User Story 1 - Obtain the next safe turn (Priority: P1)

The operator wants the worker to run without winning a race against background housekeeping.

**Why this priority**: Repeated unlucky checks currently prevent a completed worker pass.
**Independent Test**: Hold an existing write, publish a worker request, queue another background write, then release the first. The worker must enter before the later background write.

**Acceptance Scenarios**:
1. **Given** a current writer and a waiting worker, **when** that writer finishes, **then** later background mutations yield until the worker releases its turn.
2. **Given** a worker turn, **when** its authenticated service requests run, **then** ordinary authorization and preservation checks still apply.

### User Story 2 - Recover from interrupted scheduling (Priority: P1)

An interrupted worker must not leave the application permanently paused.

**Independent Test**: Expire a request with a controlled clock; background work resumes without clearing any recovery evidence.

**Acceptance Scenarios**:
1. **Given** an expired request or another boot, **when** background work seeks admission, **then** the request grants no priority.
2. **Given** malformed or replaced scheduling state, **when** the worker starts, **then** it preserves unknown state and refuses to claim it.

### Edge Cases

- Existing recovery fences remain authoritative.
- A second worker cannot replace a live request.
- Already running work finishes before yielding.
- Expiry before a new processing or dispatch boundary refuses that boundary.
- Scheduling grants no import acknowledgement, source deletion, or bulk activation.

## Requirements

### Functional Requirements

- **FR-001**: A worker request MUST reserve the next safe turn against later cooperative background work.
- **FR-002**: Authenticated service requests MUST remain usable during that turn with all existing authorization checks.
- **FR-003**: Priority MUST expire after a fixed bounded lifetime and MUST NOT be renewed by unsuccessful checks.
- **FR-004**: Unknown or replaced requests MUST NOT be overwritten or deleted by recovery.
- **FR-005**: Scheduling MUST NOT replay API collection, processing, or uncertain dispatch.
- **FR-006**: Existing holds, preservation checks, and opt-in boundaries MUST remain intact.
- **FR-007**: Contention tests MUST use controlled ordering rather than elapsed-time guesses.

- **FR-008**: A requested turn MUST process at most one selected capture before yielding, preserving native fairness during slow guarded catalog checks.

- **FR-009**: A reviewed fully cleaned report-only pass MUST retain Writer and publication checks without creating a mutation recovery marker. Existing markers MUST still refuse entry; unknown implementations and mutating passes MUST retain fencing.

### Key Entities

- **Turn request**: One worker's bounded scheduling claim, tied to its original shared writer.
- **Current writer**: Work already admitted before a request; it may finish normally.
- **Recovery evidence**: Existing records whose authority is independent of scheduling.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Controlled contention tests always admit the requested worker before a later background mutation.
- **SC-002**: An expired request cannot postpone background work beyond its declared lifetime.
- **SC-003**: Failed or uncertain operations are never repeated by the scheduling mechanism.
- **SC-004**: Live Mylar and worker health pass, Wanted searches remain queued and progressing, and preserved archive samples remain unchanged.

## Assumptions

- The worker and Mylar share the existing local writer state and owner identity.
- Matching images are deployed before opting into deterministic scheduling.
- Bulk normalization and unrelated recovery acceptance remain outside this feature.
