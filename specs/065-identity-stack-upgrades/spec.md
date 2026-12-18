# Identity stack upgrades

Prospective specification, 2026-11-04. The user expanded the active Infisical
rollout and SSO task to upgrade both Authentik and Infisical to the latest stable
application images. Database engine upgrades are outside this request.

## Targets and behavior

- Authentik: existing 2025.2.4 to 2026.8.5, through the latest patch in every
  required intervening release series. Do not use the frozen `latest` tag.
- Infisical: existing 0.165.7 to 0.167.6, with its separately maintained private
  OIDC customization rebased and tested against the target's exact source/runtime.
- Preserve accounts, password hashes, administrator membership, signing and
  encryption keys, flows, policies, templates, media, projects, existing secret
  values and machine identity restrictions. Existing app consumers keep cached
  secrets while the manager is unavailable.
- Keep existing PostgreSQL 18 engines and data locations. Retire Authentik's Redis
  dependency only at its supported migration phase; preserve recovery material.
- Preserve the working canonical public ingress and alternate-host redirect.
  Keep signup disabled, local owner login available and SSO enforcement off.

## Acceptance

1. Verify current application/configuration/data baselines and a consistent backup
   by isolated restoration before changing live writers. Record exact image index,
   platform manifest and local configuration IDs separately.
2. Rehearse the customized Infisical upgrade on a restored copy with no production mounts, published
   ports, Docker socket, outbound email or external webhook access. Confirm isolation
   before startup. Failed rehearsals must not change production. Apply Authentik's
   supported sequence using its verified original backup and per-hop health/data
   checks, following the user's request to accelerate this minimally configured
   deployment.
3. Authentik must pass all eight supported release hops. Verify queue preservation,
   UTF8, group uniqueness, RBAC/group migration, media movement to `/data/media`,
   server/worker versions and proxy-header trust. Preserve original media storage.
4. Infisical migration evidence must identify actual pending ledger entries and
   expected destructive/backfill changes. Whole-table equality is insufficient
   after schema changes. Compare protected records using reviewed old-column or
   semantic projections and prove the existing JWT can still be read unchanged.
5. On failure, stop the changed app and restore the verified compatible database,
   files, configuration and prior image. Never run an old app against newer schema.
6. Final owner login and application behavior must work for both services. Send one
   native app email from each email-capable service and verify actual receipt with
   the correct link origin. TLS/authentication alone is not delivery proof.
7. Resume identity-provider setup and additional secret migrations only after the
   upgraded core passes its data, authentication and email gates. Keep configured,
   source-tested, rehearsed and live-accepted evidence distinct.
8. Remove only operation-created disposable backup/restore/test copies after
   acceptance; preserve existing backups and detached original data volumes.
