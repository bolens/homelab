# Tasks: Deterministic worker handoff

**Input**: [spec.md](spec.md), [plan.md](plan.md)

## Protocol and controlled tests

- [x] T001 Implement the bounded original-writer request protocol in both image contexts.
- [x] T002 Prove next-turn ordering, expiry, replacement refusal and no replay with event barriers and an injected clock.

## Integration

- [x] T003 Integrate native yielding and primary API priority without changing publication admission.
- [x] T004 Integrate strict worker opt-in and request lifetime across one restricted pass.
- [x] T005 Update owning contracts, preparation and checked source manifests.

## Acceptance

- [x] T006 Pass focused native/worker installed-runtime controls and `make validate`.
- [x] T007 Back up affected state, verify restore, and deploy matching images at clear writer boundaries.
- [x] T008 Verify live worker/native health, Wanted/DDL progress, integrity and preservation; clean disposable artifacts and retain receipts.

Validation evidence: the original restricted repair passed its focused installed controls. The source-reconciliation follow-up passed the complete image gate and paired runtime acceptance; see [evidence.md](evidence.md).

- [x] T009 Verify the reviewed cleaned-report-only path retains exclusion, creates no mutation fence, preserves legacy/unknown/mutating fencing, and avoids false health failures during a live guarded read pass.


## Source reconciliation follow-up

- [x] T010 Reconcile the finite current source closure and regenerate current pins while preserving historical supplier preimages.
- [x] T011 Verify restricted read-preparation waits against the installed worker modules, retaining processing failures and every durable recovery hold.
- [x] T012 Verify admitted DDL retry/completion state and nonblocking transfer telemetry in the candidate native image.
- [x] T013 Pass the complete image gate with its normal isolation and every owning suite.
- [x] T014 Verify a fresh Restic app-data restore, deploy the matching images, and check live Wanted/DDL progress and preservation.
