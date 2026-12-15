# Plan

Use the accepted Arcane sources for adopted services. Use a private Compose
launcher for checkout-based projects whose environment values are needed
during interpolation. The launcher loads the staged Infisical cache first.
Replace retired env assignments with required references where interpolation
needs them. Both paths retain the original deployment settings.

Use app-data-only Restic snapshots following writer quiescence and native
PostgreSQL dumps or Redis checkpoints where applicable. Verify isolated
restores. Compare original records, database credential authentication,
effective runtime and native service readiness after recreation. Remove
retired copies and temporary staging only after acceptance.

Use one scoped privileged session for inventory, verified recovery, cutovers
and final checks.
