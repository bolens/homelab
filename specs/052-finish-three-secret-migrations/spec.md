# Resolve three Infisical migration blockers

## User scenarios and acceptance

Migrate Meilisearch, Calibre-Web and Zimi in that order. Each stack can
recreate from a required Infisical-backed cache after its blocker is fixed.
Complete the backup, credential read-back, runtime verification and cleanup
for each stack before advancing to the next one.

## Requirements

- Preserve the running images, service configuration and deployment owners.
- Resolve Meilisearch's image reference to the current image contents.
- Verify the Calibre library and export in place using their existing reader
  identity. Preserve filesystem permissions and media contents.
- Use a valid Infisical project slug for Zimi and preserve its access policy.
- Verify application recovery points, exact credential delivery, runtime
  equivalence and offline rendering. Retire obsolete plaintext assignments.
