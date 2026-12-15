# Implementation Plan: Arcane management

## Source ownership and constitution

Own stacks/arcane, specs/043-arcane-management, targeted Portainer retirement prose and topology source changes. Preserve existing edits in shared generated documents and Portainer contracts. Public examples use placeholders. Runtime deployment files and receipts remain private.

## Design

Pin the manager and agent to the reviewed 2.17.3 release and immutable image digests. Manager joins ingress-admin without a published UI port. A separate edge-agent definition publishes no ports. Persist each native SQLite database in a named volume. Use cgroup host access for metrics, direct Docker sockets for authorized management, resource limits, and logging labels following existing stacks. Keep projects in application-owned storage unless a separately reviewed existing project root is mounted at the same absolute path.

Use a dedicated Infisical project, prod:/, owner-only local caches, and an explicit refresh helper that refuses failed or incomplete fetches. Public preparation copies missing examples, preserves existing runtime inputs, ensures the existing ingress network, and starts no services.

## Rollout and rollback

Record runtime models and inventories. Quiesce Portainer only for its consistent backup. Back up its app data, ingress configuration, relevant credentials and an Infisical database dump through the existing Restic repository. Restore privately, compare hashes and verify database readability. Deploy manager privately, replace default administrator credentials, register the edge environment, stage credentials from the vault and start the remote agent. Verify both inventories before retiring Portainer. Keep its data and previous restart policy for rollback. Restore prior ingress configuration if routing fails.

## Validation

Check preparation twice in an isolated fixture, failed-secret-fetch preservation, quiet Compose rendering, metadata and generated documents. Run make validate. Verify live health, authentication, inventory equality, vault equality, TLS and HTTP/WebSocket proxy behavior. Record exact snapshot IDs and cleanup disposable restores and upstream review source after acceptance.


## Remaining application adoption

The follow-up owns adoption of the remaining application inventory and the
Mailpit persistence contract. Classify each running image by its actual
provenance. Keep upstream applications eligible for delayed updates and retain
custom rebuilds under manual installation with source-update visibility.

Before same-image recreation, retain a verified application-data recovery point
and compare the current native runtime contract. Use native database dumps and
compatible isolated restores. Elasticsearch uses its supported snapshot API.
Move ephemeral Mailpit storage to an empty persistent volume only after its live
SQLite database and WAL have been captured and restored successfully. Preserve
media, downloads and model payloads in place with bounded inventories and hashes.

Keep each approved live source in private Arcane project storage under the
worker's actual UID. Verify project discovery, service pull policy and effective
auto-update state. Restore the original operational exclusions only after
acceptance, adding any newly identified custom rebuilds. Retain repository pins
for Dependabot. Final acceptance includes static addresses and DNS aliases,
authenticated environment inventories, native job settings and an encrypted
recovery archive of both environments' databases and private project sources.

## v3 migration plan

Own only the Arcane stack contracts, this follow-up evidence and restricted live
Arcane deployment inputs. Keep the existing mixed checkout and unrelated changes.
Pin the matching v3.0.0 manager/agent images. Map Infisical's stable role keys to
ARCANE_ENCRYPTION_KEY and ARCANE_AGENT_TOKEN in role-specific caches. Rename
non-secret application/agent settings to the new ARCANE_ names. Preserve current
network, socket, mount, UID and resource contracts.

Capture current native state and API configuration. Quiesce the manager and agent
for snapshots, verify actual Restic coverage and restore both data sets privately.
Rehearse the candidate without a Docker socket or external networking. Verify
Goose schema-baseline compatibility, stable records and expected cron conversion.
Deploy the manager followed by the matching agent, then verify authentication,
project sources, both host inventories and automation exclusions before cleanup.
If native data checks fail, stop the affected writer and recover its verified
prior data/configuration with the prior compatible image.
