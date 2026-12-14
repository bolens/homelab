# Implementation Plan: Deemix

## Summary

Deploy the upstream v4.7.0 immutable image on the existing Caddy host. Use a named config volume and an existing-only bind to the operator-selected media directory. Disable recursive media ownership fixes. Join ingress-public, publish no host ports, and reuse the Homelab owners Cloudflare Access policy. Require connector-side JWT validation with the exact application audience. Restrict Caddy HTTP ingress to the exact tunnel connector address; deny direct origin TLS and local aliases. No new environment secrets are required. Existing ingress credentials remain in their owning Infisical projects.

## Ownership and constitution

Own stacks/deemix, this feature directory, and additive generated catalog/topology/site updates. Preserve the dirty shared checkout and existing branch. Portable examples use placeholder domains and storage paths. Runtime endpoints and credentials remain ignored/private. Use existing Restic recovery points and verify a fresh scoped configuration/database backup before ingress or secret-manager changes.

## Deployment and rollback

Record Caddy, tunnel and Infisical images/configuration. Back up Caddy configuration, Infisical config and a consistent PostgreSQL dump to existing Restic; restore bytes and validate dump readability before mutation. Add a hostname route without changing other tunnel entries. Validate Caddy before graceful reload. Roll back only the new route/snippet/container on failure, preserving the named config volume and downloads. No shared service recreation or VPN changes.

## Validation

Verify preparation twice in a synthetic fixture with a stub Docker command, missing-storage refusal, preserved configuration, digest pin, no published port, container readiness, native storage writes, anonymous Access redirects, direct origin HTTP/TLS denial and owner-authenticated public tunnel access. Recreate Deemix and check configuration hashes. Use the native login.json format with an Infisical staging helper and verify the supplied owner ARL. A representative music download remains manual. Run focused validators and make validate. Retain compact private receipts and remove disposable staging/restores.
