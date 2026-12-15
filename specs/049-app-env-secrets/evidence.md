# Acceptance evidence

Verified on 2026-11-20. Password Pusher and Maloja now take six unchanged
credential values from their respective Infisical production projects. The
verified local caches use mode-`0600` files under mode-`0700` directories.
The default Password Pusher Compose path and Maloja's accepted Arcane source
require their caches. Offline model rendering passed, and missing caches caused
Compose to reject the model.

Both services were recreated on their existing image contents. The deployment
comparison verified credential bytes, remaining environment, process settings,
mounts, networks, resource limits and labels. Password Pusher's private override
preserves the container labels recorded before migration. Both native readiness
checks and HTTPS probes passed. SQLite integrity and protected record
comparisons passed.

The existing Restic repository holds the verified recovery point for the
deployment inputs, application state, Infisical PostgreSQL dump and Redis
checkpoint. Isolated restoration verified file contents and metadata, database
readability and application SQLite records. The private operations receipt
records the snapshot and scope. Temporary imports, restore fixtures and
staging were removed. Six obsolete env or Compose assignments and two
duplicated values in a saved diagnostic were removed from the delivery inputs
and diagnostic. Encrypted recovery material and required local caches remain.

`make validate` passed. It rendered 241 Compose stacks and skipped the
externally generated PostHog bundle. Both new overrides passed focused
synthetic raw-value and missing-cache checks.
