# Sequential Infisical migration for ten stacks

## User scenarios and acceptance

The operator can find the next ten deployed stacks with unmanaged environment
credentials and recreate each from credentials staged from Infisical. Existing
values and required application state survive. The operator can recreate each
stack offline from a restricted cache. A missing cache blocks deployment.

Each stack passes its recovery, credential read-back, deployment and runtime
checks before it counts toward the batch. Remove obsolete plaintext assignments
only after verifying the planned source. Preserve existing bootstrap behavior,
application account records and required native state.

## Requirements

- Verify the secrets manager recovery point before importing anything.
- Verify an application recovery point for each stack before its cutover.
- Process one stack at a time and preserve its image, network, privileges,
  mounts, resources and deployment owner.
- Reuse canonical entries when the same credential already has a known owner.
- Remove disposable files and retired assignments. Keep accepted caches and
  encrypted recovery points.
