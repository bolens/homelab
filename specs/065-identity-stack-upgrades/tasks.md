# Tasks

- [x] Verify latest stable targets and supported Authentik release sequence.
- [x] Freeze old private image/apply helpers; record schema-upgrade incompatibility.
- [x] Rebase private capability source and native/type/build checks to Infisical 0.167.6.
- [x] Review exact pending Infisical migrations and protected-data assertions.
- [x] Prepare and verify application-consistent backups and isolated restores.
- [x] Rehearse the Infisical migration, Viewer access and audit capture in isolation.
- [x] Update all affected public stack contracts and generated views; validate.
- [x] Publish private Infisical digest and upgrade live with preservation proof.
- [x] Upgrade Authentik sequentially with queue/media/RBAC/proxy checks.
- [x] Verify owner login, app behavior and native email receipt for both services.
- [ ] Clean operation-only copies and resume SSO plus additional secrets rollout.

Infisical 0.167.6 acceptance includes all 750 retained old-column projections, scoped Viewer read/write denial, native audit persistence, owner reload persistence and confirmed recovery email using the canonical host. Authentik completed all eight supported release steps to 2026.8.5, preserved protected records and media, retained the existing owner session across reload, and sent a native worker email confirmed received by the owner. Private operational evidence and image sources remain outside Git.
