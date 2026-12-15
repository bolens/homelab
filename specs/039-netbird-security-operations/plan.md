# Plan: NetBird security operations

Read the current API and deployment before each mutation. Keep public examples
portable and runtime details in the existing private operations directory.
No base Compose, ingress, port or public catalog change is planned.

1. Capture current security/API/config state and obtain the routing owner's release.
2. Reuse the Auditor poller for events, approval counts and credential inventory.
   Persist a first-run watermark; expose category aggregates without PII labels.
3. Add a persistent restricted probe using the pinned native client image in the
   existing guarded bridge, with SSH, forwarding and exit selection disabled.
   Execute DNS, HTTPS and denial checks inside its network namespace.
4. Add separate administrative Linux posture, preserving existing version checks.
   Verify native/key SSH and mobile policies; rollback policy attachment if needed.
5. Prepare human MFA enrollment and protected recovery handling. Rotate the
   read-only PAT through verified Infisical delivery with old-token fallback.
   Use an owner-authenticated renewal helper only when a scoped credential can
   perform that task without granting an elevated token to the poller.
6. Extend existing backup paths, verify a complete isolated restore and independent
   Tailscale recovery, then remove temporary bootstrap credentials and fixtures.

Constitution checks: no runtime secrets in tracked files; no broader application
ports/routes; explicit NET_ADMIN/tun only in private probe contract; no arbitrary
Docker socket for a service; preserve current identities and unrelated work.

Rollback: verified prechange Restic snapshots; restore previous poller/rules/cache
and policy attachments. Never reset enrollment, encryption keys or database state
to repair a failed probe. Coordinate quiescence with the active routing owner.
