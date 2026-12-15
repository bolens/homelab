# Dawarich and SearXNG recovery and credential delivery

## User scenarios and acceptance

Migrate Dawarich first. Verify a native PostGIS restore and original records
before adopting the existing database and secret key in Infisical. Verify
Dawarich before moving on to SearXNG.

Rebuild SearXNG and the missing sidecar image from their reviewed sources.
Update the SearXNG base image. The updated deployment retains the custom
engines and hardening, working JSON configuration and both services'
shared sidecar credential.

## Requirements

- Preserve existing credential bytes and required application state.
- Verify the Infisical and per-stack Restic recovery points in isolation.
- Compare the rebuilt customization with the current deployment before use.
- Require private local caches for the accepted deployment paths and verify
  offline rendering and missing-cache refusal.
- Retire old plaintext copies and disposable operation files after verification.
