# Plan

Restore Dawarich's native dump to a database created from PostgreSQL
`template0` in the matching isolated PostGIS image. Keep the running Dawarich
images and existing Arcane project. Stage required raw caches for the two
credential consumers.

Select the verified current SearXNG registry tag and digest. Build both
custom images from clean pinned source archives with zero-fuzz patches.
Match the patched Python engines and PHP sidecar code against live sources.
Rehearse native settings and sidecar authentication on an isolated network,
then preserve the accepted Compose topology and live Valkey service.

Use verified Restic recovery and the previous compatible serving image for
rollback. Build and verify a compatible replacement sidecar before changing
the live container. Preserve normal backup retention.
