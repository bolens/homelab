---
name: secret-exposure-review
description: "Check owned application responses and supplied deployment artifacts for unintended secret disclosure while collecting redacted evidence."
---
# Secret exposure review

Define the supplied repositories, files, application paths and test identities in scope. Prefer configuration review and known application routes over broad path guessing. Inspect publicly served configuration, JavaScript bundles, source maps, debug responses and error pages when those resources belong to the authorized application.

Distinguish public identifiers and intentional browser configuration from credential material. Trace a suspected value to its consumer and privilege boundary using source or documented format. Do not try a suspected credential against an unrelated service or use it to obtain additional data.

For Infisical-backed deployments, review the delivery contract from supplied evidence. Check that accepted caches are private, failed refreshes preserve them, startup can read the intended cache and obsolete secret assignments do not override it. Native encrypted state and required local caches can remain necessary consumers.

Record file or response location, key name, credential class, exposure audience and a short redacted context. Hash or partially mask evidence only when needed to correlate copies. Keep full values out of chat, reports, shell history and reusable skills. Avoid opening unrelated user records merely to prove impact.

Recommend removing the exposure and coordinating rotation with every known consumer. A manager import does not rotate a credential. Retest that the exposed resource no longer discloses the value and that intended authentication still works.
