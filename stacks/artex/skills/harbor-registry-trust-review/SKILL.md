---
name: harbor-registry-trust-review
description: "Assess Harbor project isolation, anonymous access, robot-account permissions and image provenance with controlled registry fixtures."
---
# Harbor registry trust review

Identify the owned registry, expected public and private projects, authentication mode and authorized test identities. Inventory project visibility, user and robot permissions, expiry and scan policy using redacted metadata. Separate project-scoped robots from system robots with permissions across projects.

Build a small allowed-and-denied matrix for manifest listing, pulling, pushing and administrative operations. Use an ordinary low-privilege identity and a synthetic repository where changes are authorized. Verify anonymous denial against a known private artifact. A registry authentication challenge alone does not prove denial after a scoped bearer token is issued.

Keep test image publication in a designated disposable repository. Do not change production tags, delete images or trigger retention or garbage collection during a read-only review. Record the minimum permission needed for each operation and compare it with actual robot scope.

For provenance, distinguish OCI index, platform manifest, image configuration digest and daemon image ID. Verify the deployed reference against the published artifact and intended source. Review available signatures, attestations, SBOMs and vulnerability-scan timestamps. A missing or stale report cannot establish that an image is clean.

Report authorization results, exact artifact identity, scan coverage and provenance gaps. Redact registry passwords, bearer tokens and robot secrets. Retest the intended deployment pull and denied cross-project access after remediation.

[Harbor robot-account guidance](https://goharbor.io/docs/edge/administration/robot-accounts/)
