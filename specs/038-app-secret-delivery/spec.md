# RomM and Cal.com secret delivery

Status: completed and verified, 2026-11-06. Scope expanded by the operator: migrate credential delivery and update both
stacks to current stable images, including dependent databases. Preserve
credential values, public access and media.

## User scenarios and acceptance

1. An operator finds the existing application credentials in dedicated Infisical
projects and removes their literal assignments from ordinary environment files.
The original values, aliases, encryption/session identity and provider access
remain unchanged.
2. An operator starts or recreates either stack with the complete owning local
configuration and a verified private cache, including while Infisical is offline.
Missing or altered cache material blocks lifecycle operations without disclosure.
3. Users retain their accounts, scheduling data, game catalog and associated
metadata. Service checks work after migration. Reviewed stable images replace the prior images. Volume identities, permissions,
networks, ingress, resource limits and unrelated settings survive.
4. An operator can recover application state from an actual verified snapshot in
the existing backup repository. Media remain in place, inventoried and hashed.
No temporary full application backup trees or media copies are created.

## Requirements

- Preserve existing credential values. Do not rotate secrets or duplicate a
producer-owned canonical secret in another project. Protect all temporary data.
- Verify a consistent recovery point and isolated database restore before writes
that could affect the target applications or the secrets manager.
- Include all application state and configuration, dependent databases and any
app-data binds. Exclude ROM/media payloads from backups and restore copies.
- Compare complete effective runtime environments and protected database records
before and after migration. Healthy containers alone are insufficient.
- Preserve unrelated repository edits and concurrent maintenance ownership.
- Remove operation-created staging and disposable restores after successful
verification. Retain recovery snapshots under the existing retention owner.

## Success criteria and edge cases

Both stacks consume identical credentials from canonical secret-manager records
and verified private local caches. No migrated literal remains in the ordinary
env inputs. All existing application records and media remain accounted for.
Absent cache, tampered cache, unsupported values, existing project/value conflicts,
failed restore, missing storage mounts and source/runtime image drift are detected
before unsafe deployment. No credential rotation, bulk ROM scan,
notification test, new public exposure or retention change is included.

## Entities

Application project and key, local cache and fingerprint, owning deployment file
set, consistent database baseline, Restic snapshot, media inventory, final receipt.
