# Implementation plan

Use native OIDC clients in Authentik with strict app callbacks and user-bound policy checks. Preserve existing Authentik applications and local MFA flows. Inspect each installed account-matching implementation before first sign-in.

Use dedicated Infisical projects and Viewer machine identities. Stage credentials outside Git and app containers. Mealie uses read-only file mounts for its existing signing files and raw env-file delivery for OIDC. Linkding extends its existing cache with its OIDC secret. Compose 2.30 or later is required for raw env-file parsing.

Restore complete application volumes and configuration in isolation. Verify SQLite integrity and protected record projections. Restore consistent backend database snapshots and compare every table's row fingerprints. Recreate only the selected applications using their current images and owning Compose definitions, retaining the existing SMTP overlay and networks.

Verify fresh SSO and reload, original owner IDs and roles, unchanged signing values and protected records. Run Mealie's native mail test and obtain inbox confirmation. Preserve rollback copies until acceptance, then remove only this operation's disposable copies.

Public scope: both stack README/env/metadata contracts, optional cache overlays and the explicit Infisical staging helper. Ingress and preparation behavior remain unchanged. Run focused staging/Compose checks, generated documentation checks and make validate. Secrets and live evidence remain private.
