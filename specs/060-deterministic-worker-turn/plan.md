# Implementation Plan: Deterministic worker handoff

**Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)

## Summary

Publish one bounded request in the existing writer directory. Native operations recheck it under the original Writer, release and yield before doing work. Primary-key service API operations retain priority while still performing full native admission. The worker owns its request across one restricted pass; existing writer locks, publication guards, and journals continue deciding all mutations.

## Technical Context

Python 3.10-compatible shared helper, copied identically into Mylar and worker images. Existing local volume/bind mounts only. Strict boolean opt-in in normalizer configuration. Request lifetime is at most 300 seconds on the same boot; no renewal. Requests bind original writer directory/lock physical identities and an exclusive nonce. Expiry, replacement and malformed state grant no scheduling authority. No API collection or uncertain operation retries are introduced.

## Constitution Check

Portable examples and placeholder configuration remain. No ports, privileges, devices, networks or media mounts are added. Preparation remains idempotent and does not activate the option. Existing app-data backups cover scheduling state. Deploy native support first, then worker opt-in; rollback disables opt-in and restores compatible images after a clear writer boundary.

## Project Structure

- `stacks/mylar3/config/writer_turn.py`: scheduling protocol, shared with worker.
- `stacks/mylar3/config/native_writers.py`: yield before ordinary native admission; preserve primary API admission.
- `stacks/mylar3/config/patch_writer_turn.py`: checked installation in existing images.
- `stacks/komga/normalizer/{pack_only,publication_guard,normalize}.py`: turn scope, bounded lock entry and opt-in validation.
- Both owning READMEs, configuration example and preparation messages explain matching rollout and limits.

## Validation and live acceptance

Use event barriers and an injected clock for request ordering, expiry, replacement, no replay and recovery-fence refusal. Run existing native and worker controls in their actual runtimes, then repository validation. Verify paired live module hashes, fresh admitted health, a completed recurring check, Wanted queue progress, database integrity and original archive sample hashes. Keep original payloads and Restic recovery points. Remove disposable restores and credential staging after acceptance.

Native scheduling observes the original bounded request before waiting for raw exclusion and rechecks under Writer. Raw-lock timeout and scheduling expiry are separate. Nonblocking lock-entry probes permit observing a newly published request while waiting; only acquisition is retried, never a body or exit. A later request cannot extend the waiting caller's original scheduling deadline.

A fully confirmed and cleaned capture only reads current archives and prepares a typed report. Its reviewed implementation advertises a class capability; the installed adapter checks the exact original methods before adding it. Deterministic restricted passes with this capability retain Writer and all publication proof checks but create no mutation recovery marker. Existing markers still refuse entry, and unknown implementations and mutating passes preserve the original fencing.

Source reconciliation keeps the frozen upstream implementation and its finite control closures together. Durable recovery refusal is never retried as raw lock contention. The normal health probe requests a bounded ten-second Writer wait and retains all authority, progress and fifteen-minute stall checks. Full image acceptance requires the installed canonical source, genuine pipeline and complete owning suites; focused tests alone do not replace it.

Restricted recurring preparation propagates a known native read-side busy probe before collecting reader data. Only that pre-processing phase may report a wait. All recovery markers, processing and dispatch failures retain their review behavior; waits preserve both the previous completed-check time and earlier uncertainty. The default full-cycle preparation policy is unchanged.


DDL retry, cooldown and completion state must acquire native admission before the state lock. Completion waits may retry only failed admission entry, never a mutation or exit. Provider requests and archive streaming remain outside Writer. Transfer telemetry samples use immediate raw exclusion, recheck pending worker turns under that exclusion, and still require full native admission; contention skips the optional sample. The direct persistent-store guard remains enforced.

The canonical workflow owns rolling observations directly. The queue installer normalizes its known earlier header and preserves exact canonical bytes on repeated installation. The shared producer refreshes current cohort hashes, required canonical SDK pins and the configured-base installer digest together, while preserving historical source fixtures and all acceptance flags.
