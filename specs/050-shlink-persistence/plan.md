# Plan

Mount the complete Shlink SQLite directory on a new local named volume. Keep
the existing `/data` mount. Capture the old writable layer while the writer
is stopped. Back it up through the existing Restic repository and check the
isolated restore before replacing the production container.

Restore the pre-import Infisical database on an isolated PostgreSQL instance.
After verifying live Shlink on persistent storage, import the existing values,
verify exact read-back and stage a required local Compose env file. Recreate
using the existing image and compare the SQLite records and API behavior again.

Keep the public override opt-in. Preserve effective exposure, health checks and
preparation behavior. Validate Compose, stack metadata and deployment guidance.
