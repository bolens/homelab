# Migrate ten more stack environments to Infisical

## User scenarios and acceptance

Ten deployed stacks move existing environment credentials to Infisical one at
a time. Each cutover verifies recovery, the new delivery path, application
health and original records before the next stack is changed.

The accepted deployment entry point requires a restricted credential cache.
It renders offline with the cache and refuses a missing cache. Existing
credential values, deployments, application data and image contents survive.
Obsolete plaintext assignments and disposable operation files are removed.

## Requirements

- Verify Infisical recovery before the first canonical write.
- Verify each stack's application-data recovery point before its cutover.
- Preserve health checks, running images, native credentials and database
  roles, deployment ownership, network attachments, mounts and privileges.
- Maintain the application and database aliases that share a credential.
- Keep media and payloads in place and preserve normal Restic retention.
