# Acceptance evidence

Verified on 2026-11-20. Meilisearch, Calibre-Web and Zimi completed their
cutovers in order in one privileged session. The pre-import Infisical
PostgreSQL recovery and Redis checkpoint passed. Each stack has an
individually verified Restic snapshot and deployment receipt.

Meilisearch uses the local digest of its existing 1.54.1 image. Its private
override replaces the inline environment mapping so the staged master key
can load after the old assignment is removed. The isolated database restore
and live API checks matched the original index, its settings and four
API-key records. The original index contained zero documents.

Calibre-Web's two SQLite app-state files passed integrity and protected record
checks. The existing filesystem owner read and hashed all 827 files across
the library and export before and after recreation. The files stayed in place.
The native login page returned HTTP 200.

Zimi's Infisical project uses the `zimi-secrets` slug. Both SQLite databases
passed integrity and protected record checks. The library inventory was
empty before and after recreation. Its management API accepted the existing
username and password and returned HTTP 401 without credentials.

Three unchanged credentials now load through required private caches.
Offline rendering passed and refused missing caches. Six retired env or
Compose assignments, temporary import files and disposable restore material
were removed. Verified recovery points and the required caches remain.

`make validate` passed and skipped the externally generated PostHog bundle.
