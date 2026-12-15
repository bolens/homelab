# Implementation Plan: Navidrome host migration

**Date**: 2026-11-13 | **Spec**: [spec.md](spec.md)

## Summary

Capture the actual deployment, verify recoverability, then migrate Navidrome's application state to Grove SSD storage beside the unchanged local music library. Preserve external routes and internal service identity through a narrowly scoped private transport. Import existing environment secrets into Infisical without rotation and supply an offline cache.

## Technical Context

- Current release: Navidrome 0.64.2, SQLite database and artwork/cache named volume on Bamboo.
- Current music: Grove filesystem accessed through an NFS bind on Bamboo.
- Target: Docker Compose on Grove with local music and SSD app data.
- Existing ingress: Bamboo Caddy and Cloudflare Tunnel, plus media-services clients.
- Credential inspection found two empty Last.fm environment fields. Preserve an empty environment cache and record the two native JWT signing keys and existing integration-session records in Infisical without changing their database values.
- Verification: file hashes and metadata, SQLite integrity and stable-record comparisons, range-request byte checks, private bind exposure and offline cache rendering.

## Constitution Check

- Public sources retain placeholders and immutable image pins.
- Affected Compose, environment example, metadata, preparation, ingress and README contracts move together.
- User authorization covers migration, scoped lifecycle actions, vault import and image update. Backups and restore verification precede changes.
- No media copying, volume deletion, backup pruning or unrelated stack recreation.
- Focused validation precedes `make validate`. Existing mixed checkout work remains untouched.

## Sequence and rollback

1. Record deployment generation, source configuration, data paths, native records, release evidence and media baseline.
2. Quiesce only Navidrome, back up its state and configuration with explicit Restic sources, restore in isolation, and compare hashes, metadata and database integrity.
3. Verify a consistent Infisical database recovery point before importing credentials. Import unchanged values and verify exact read-back.
4. Restore the accepted app state onto verified Grove SSD storage. Rehearse the chosen image without ingress, library writes or outbound integrations.
5. Render and compare the complete target contract with the source. Start only the target writer, switch the preserved ingress identity and verify authenticated playback.
6. Verify stable records and media baseline, retain the stopped source and recovery receipts, remove disposable restores and staging.

If acceptance fails, stop Grove Navidrome, restore the prior ingress identity, and resume Bamboo with its original compatible image and unchanged original data. If original state is damaged, recover from the verified Restic snapshot before resuming.

## Source ownership

- Public contract: `stacks/navidrome/` and this feature directory.
- Private runtime: restricted operation directory and Grove deployment directory.
- Infisical: dedicated stack project, `prod:/`, plus required private cache.
- Existing Caddy/tunnel policies remain authoritative. No automatic Arcane adoption is implied.
