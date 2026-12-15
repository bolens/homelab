# Acceptance evidence

Verified on 2026-11-21. Ten stacks passed sequential cutover.

1. Nodepad
2. Tailscale exporter
3. Jellystat
4. DocuSeal
5. Firefly III
6. Dependency-Track
7. Social-Hunt
8. Joplin Server
9. AFFiNE
10. Guacamole

The pre-import Infisical PostgreSQL restore and Redis checkpoint passed.
Each accepted stack has a verified Restic recovery point. Recoveries checked
file bytes and metadata and used native PostgreSQL restores where applicable.
Authenticated queries passed for all seven migrated PostgreSQL services.
The Tailscale exporter returned Prometheus metrics and Joplin returned a
successful readiness response through its HTTPS ingress.

The recreated services retained their image contents, process settings,
resource limits, mount identities and networks. Social-Hunt's accepted
launcher explicitly preserves the original primary network. Guacamole's
duplicate database definition in Arcane and its active checkout-based
database launcher both use the managed credential.

Verified 28 runtime bindings against 18 canonical Infisical entries and
checked all 17 accepted caches. Compose rendered offline and rejected missing
caches. Removed 34 retired plaintext assignments and disposable imports,
database staging and restores. The required local caches and encrypted
recovery points remain.

Dawarich was deferred after its isolated restore fixture conflicted with a
pre-created PostGIS schema. SearXNG was deferred because its running 4get
sidecar image could not be resolved locally for recreation. Both workloads
passed final readiness checks.

`make validate` passed and skipped the externally generated PostHog bundle.
