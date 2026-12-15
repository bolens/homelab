# Implementation plan: reader improvements

Date: 2026-11-05. Spec: [spec.md](spec.md). Existing shared branch is preserved.

## Summary

Apply guarded compatibility patches to pinned Ladder and Marreta sources. Add Readeck and Wallabag with persistent SQLite storage, scoped Infisical secrets, protected Caddy ingress, owner-only Cloudflare Access and Authentik. Inspect existing FreshRSS feeds before applying selectors. Extend existing monitoring and verify Restic coverage. Verify public retrieval and private-network denial.

## Technical context

Linux amd64 Docker Compose. Go Ladder, PHP Laravel Marreta, Go Readeck and PHP Symfony Wallabag. Persistent SQLite and article files. Existing Caddy, Authentik, Cloudflare Tunnel/Access, Infisical, Kuma and Restic are shared dependencies. Local guarded patches use native build-time regression fixtures. New readers are independently deployable public examples. Existing shared services keep their owning deployment configurations.

## Constitution check

Pre-design: pass. Public examples use placeholders, complete contracts change together, lifecycle operations are user-authorized, backup verification precedes persistent mutations. No blanket Git or shared-service recreation is permitted.
Post-design: require exact image/source pins, no published reader ports, whole-site authentication, private-network denial evidence, preserved runtime settings, generated documentation and focused plus full validation.

## Research and implementation structure

Research agents investigate current reader contracts and existing operational integrations. Parent reviews actual upstream source before patching. Sources: stacks/ladder, stacks/marreta, stacks/readeck, stacks/wallabag, stacks/freshrss, monitoring sources and documents/topology.yaml. Private operational scripts and receipts remain outside Git.

## Operation ordering

1. Capture source/image/config/data baselines. Back up affected shared databases and verify isolated restores before changing identity or secrets state.
2. Prepare and test immutable reader builds and complete new stack contracts.
3. Configure new secrets and identity providers, deploy new applications and add ingress only after access policies are ready.
4. Quiesce existing persistent applications, verify restored copies, update only affected services and compare data.
5. Apply tested FreshRSS extraction and scoped monitoring additions with verified backups.
6. Verify scheduled backup inclusion, network denial, article behavior, edge authentication and application health independently.
7. Run repository gates, review public diff for secrets, retain concise receipts and remove operation-created temporary backup copies only after successful proof.

## Rollback

Keep prior image IDs and verified config/data copies until application and data checks pass. Restore prior application image/config and verified state if preservation fails. Preserve existing shared identity policies, backup history and unrelated monitors. Remove only newly created resources when rolling back a new deployment.
