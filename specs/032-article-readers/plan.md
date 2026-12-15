# Implementation Plan: Article readers

**Branch**: shared checkout with scoped writes | **Date**: 2026-11-05 | **Spec**: [spec.md](spec.md)

## Summary

Add independent Ladder and Marreta stack contracts, then deploy the new services through existing Caddy, Cloudflare and Authentik. Ladder reuses shared FlareSolverr. Marreta needs a private CDP browser sidecar, which FlareSolverr cannot replace. Infisical owns Marreta application secrets; stage them privately for availability during secret-manager outages.

## Technical Context

**Language/Version**: Docker Compose 2.30+, Bash, YAML; Python 3 for validation.
**Primary Dependencies**: Ladder v0.0.23, a guarded Marreta 3.0.5 compatibility build, digest-pinned Lightpanda, existing FlareSolverr, Authentik embedded outpost, Caddy, Cloudflare Tunnel.
**Storage**: Ladder local read-only YAML rules; Marreta named volume with SQLite, cache and configuration.
**Testing**: Isolated preparation fixtures, exact Compose renders, metadata/catalog/topology gates, native application and authentication probes.
**Target Platform**: Linux Docker host, amd64/arm64 upstream images.
**Project Type**: Independent portable homelab stacks plus scoped deployment.
**Performance Goals**: Bounded personal use; no bulk scraping or concurrent browser benchmark.
**Constraints**: No published application/browser ports, no new privileges/socket mounts, private secrets, preserve unrelated dirty checkout and shared service settings.
**Scale/Scope**: Two reader applications and one private browser, reusing existing infrastructure.

## Constitution Check

- Portable examples: placeholder origins and credentials only. PASS before research and after design.
- Complete contracts: Compose/env/metadata/preparation/ingress/README together. PASS by planned scope.
- Preparation: fixture-tested, no lifecycle actions. Live operations separately authorized by user. PASS.
- Security: whole-site forward auth; no native OIDC claim; private browser and deliberate solver-network membership. PASS.
- Generated truth: update topology source and run catalog/topology/site generators. PASS by planned checks.

## Project Structure

- `stacks/ladder/`: Compose, env example, rules example, preparation, metadata, Caddy example, README.
- `stacks/marreta/`: Compose, public settings and private-secret examples, preparation, metadata, Caddy example, README.
- `scripts/tests/test_article_reader_preparation.py`: isolation and preservation checks.
- `documents/topology.yaml` and generated catalog/topology/site output: integration owner is this task, preserve existing additions.
- `specs/032-article-readers/`: feature contract and evidence.
- Private operation directory outside Git: authorization, backups, isolated restore, API inputs and deployment receipts.

**Structure Decision**: Follow existing per-stack ownership. Retain the current shared branch and index without staging unrelated changes. Shared generated files receive only generator-produced additions.

## Recovery and deployment order

Capture active Caddy configuration and Authentik/Infisical application baselines. Before shared persistent changes, use consistent database dumps, restore into network-isolated matching-image PostgreSQL, compare protected tables and required counts. Back up configuration and state the change can affect. New empty reader state needs no pre-existing data migration. Add narrow owner access bindings, attach proxy providers to the existing embedded outpost without replacing its providers, validate Caddy then gracefully reload, add only the two DNS/tunnel routes. Verify denial and authenticated access, then recreate only Marreta after a verified state backup and compare SQLite/cache state. Remove only operation-created temporary backup/restore copies after confirmed success, otherwise retain evidence.

## Complexity Tracking

No constitution exceptions. Proxy SSO does not remove Marreta's local administration login. A stable Lightpanda pin must pass the actual Marreta CDP path before acceptance.

## Implementation adjustment

Native end-to-end testing found bundled Guzzle 8.3.0 rejects Marreta's redundant HEAD cURL option. The bounded custom image removes that option and runs original/fixed native HTTP regression gates during build. `.github/custom-images.json` and `documents/CUSTOM-IMAGES.md` own publication. No published artifact is claimed before delivery. Marreta also requires a trailing WebSocket slash and exact PHP Origin allowance on its private browser. Upstream rejects HTML shorter than 5120 bytes, so full-reader acceptance uses a larger public static page. Request counters changed during controlled fetch tests and are checked for bounded monotonic increments. Account and rule rows match exactly. SQLite sequences are checked for monotonicity and row coverage.
