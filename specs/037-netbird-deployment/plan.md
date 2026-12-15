# Implementation plan: NetBird deployment

**Date**: 2026-11-06 | **Spec**: [spec.md](spec.md)

## Summary

Use the existing independent NetBird stack, immutable latest stable images, Caddy
with h2c upstreams, and explicit Infisical-to-local configuration staging.
The operator selected Grove and approved scoped router forwarding. Cloudflare
provides DNS-only resolution for native protocol compatibility.

## Technical context

Docker Compose on Linux, Python 3 secret staging, upstream SQLite in the portable example and a private
PostgreSQL17 deployment for the extended runtime, Caddy
HTTP/2 and WebSocket ingress. Native management and signal require gRPC. A public
Cloudflare HTTP tunnel cannot provide the complete native client control plane.
The existing example incorrectly forces HTTP/1.1 on its h2c upstream.

## Constitution check

- Portable placeholders only in tracked examples.
- Update affected stack contract surfaces together.
- No runtime secrets in output, Git, or examples.
- User authorized scoped deployment and latest stable releases.
- Verify actual Restic snapshot and isolated restore before replacing config.
- Preserve unrelated checkout work and shared service policies.
- Gate public exposure on protected first-admin enrollment and protocol proof.

## Project structure

`stacks/netbird/` owns Compose, examples, preparation, metadata, documentation and
secret staging. `specs/037-netbird-deployment/` retains decisions and evidence.
Private operation receipts and configs remain outside Git.

## Rollout and rollback

Back up existing NetBird and ingress configuration to the existing Restic repo,
restore into isolated storage and compare hashes. Existing NetBird volume is
absent and configuration has placeholder keys, so no accounts or peers exist.
Generate keys once in a dedicated Infisical project, compare exact read-back, and
stage a private config. Start only NetBird and verify local protocols before
public exposure. If acceptance fails, stop only the new service and restore its
configuration. Preserve shared ingress and snapshot retention.

## Private deployment extension

The private server, flow receiver and enricher inherit official vendor images.
Exact binary and function-preimage guards reject unknown releases. Accepted
artifacts are published only to the existing private Harbor project and
deployed by the actual pushed registry digest. Authentication and authorization
remain intact. The private rebuild helper and provenance own the update path;
the public Community Compose contract remains portable.

A verified frozen SQLite recovery point precedes migration. Create schemas as
the restricted application role, migrate all four stores using a scoped admin
connection, verify upstream row counts and compare API identities/configuration.
Runtime services use the restricted role. PostgreSQL and authenticated bounded
NATS remain on the dedicated application network with no published ports.
The flow RPC path precedes generic gRPC in Caddy.

Post-migration backups quiesce affected writers and native clients, fingerprint
PostgreSQL tables, stop dependencies last and restore a cold archive into a
network-isolated compatible database. All table counts and content digests must
match before original services resume. Preserve exit-supervisor pause ownership,
host-PID-namespace process selection, plugin guards and key-SSH recovery files.
Retain the verified prior snapshot and compatible image for rollback.
