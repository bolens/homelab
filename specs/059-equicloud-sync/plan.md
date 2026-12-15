# Implementation Plan: Private Equicord settings sync

**Date**: 2026-11-24 | **Spec**: [spec.md](spec.md)

## Summary
Deploy upstream Equicord/Equicloud with a single-node ScyllaDB and a dedicated Caddy origin. Keep the public example independently deployable, with local grove values outside Git.

## Technical Context
- Compose on Linux amd64; upstream Rust service and ScyllaDB 2025.3.1.
- Pin reviewed image digests. API: 512 MiB; Scylla: 1 GiB working memory, 3 GiB limit; proxy: 128 MiB.
- Private internal database network; API also has outbound HTTPS for Discord. Proxy alone joins external ingress network.
- Named database volume; private deployment/cache configuration. No media.
- Explicit Discord origins; no wildcard CORS, open registration, metrics or host port publishing.
- Infisical prod:/ owns OAuth client credentials and account allowlist; raw env_file avoids interpolation of secrets.

## Constitution Check
Portable placeholders, complete stack contract, preserving preparation, scoped authorized deployment, explicit ingress/persistence/resources and generated documentation satisfy all five principles. Before shared ingress mutations, verify the existing Restic recovery point and isolated restore. Fresh EquiCloud data has no pre-deployment baseline.

## Project Structure
- stacks/equicloud/: Compose, examples, preparation, private-cache staging helper and README.
- documents/topology.yaml: category membership; regenerate catalog, topology and Pages.
- specs/059-equicloud-sync/: acceptance contract, plan, tasks and observed evidence.

## Verification and Rollback
Use isolated preparation fixtures, exact Compose file paths and synthetic raw secrets, helper failure/success checks, metadata/preparation audits and make validate. Deploy only after real credentials are available. Verify HTTPS health, OAuth settings/callback URL, CORS, denied anonymous API access and absence of published ports. User authorization and two-client synchronization remain manual unless a client is available.
Stop only this new project on failed rollout and remove only its new hostname route after preserving shared configuration. Retain its database volume; never delete shared networks or volumes. For later updates, quiesce API and database, back up configuration/cache and database volume with existing Restic, verify isolated restore, then compare native records after rollout.
