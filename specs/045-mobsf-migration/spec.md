# MobSF migration

## User scenario

The operator opens the configured HTTPS hostname from outside the LAN,
passes Cloudflare Access, and signs in with the existing MobSF account.
Existing analysis records and files are available after migration.

## Requirements

- Run the existing pinned MobSF release under Docker Compose with persistent state.
- Store the current local username, password and API key in Infisical at `MobSF / prod / /`.
- Route requests through Cloudflare Tunnel and Caddy. Limit the application to
  authenticated users and keep the container port off the host network.
- Preserve the Podman source through acceptance so the operator can roll back.

## Acceptance

Compare persisted files and SQLite records before and after import, verify
Infisical read-back and MobSF sign-in, and check the public Access gate and
the Caddy-to-application path separately.
