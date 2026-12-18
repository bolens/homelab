# Implementation Plan: Infisical one-app pilot

**Branch**: `codex/infisical-pilot` | **Date**: 2026-11-04 | **Spec**: [spec.md](spec.md)

## Summary

Repair the existing stack contract without changing images or PostgreSQL storage layout. Keep the app's extensible env file, restrict PostgreSQL to its own variables, add an application health check, protect generated config permissions and document exact Compose interpolation. Use LAN HTTPS by default. Public tunnel routing stays opt-in and requires the operator's existing trust boundary.

## Technical Context

Docker Compose, PostgreSQL 18, Redis, Caddy and Python 3 standard library. Source baseline: `8e7b3b4`. Separate worktree preserves the dirty operational checkout. Existing images and volumes remain unchanged. Grove's deployed Compose JSON differs from the portable example and must be handled separately.

## Constitution Check

Portable placeholders, complete affected contracts, idempotent preparation, private diagnostics and isolated validation are required. No additional ports, networks, privileges or Docker socket mounts. An optional SMTP override mounts a verified public certificate read-only, sets additional Node trust and maps its DNS identity to the existing relay inside Infisical only. It preserves TLS and hostname validation. No application image update or data migration.

## Ownership

- `stacks/infisical/`: Compose, preparation, ingress, env contract, recovery and pilot guide, staging helper.
- `stacks/convertx/`: opt-in env-file override and explanatory README.
- This feature directory: prospective requirements, tasks and acceptance evidence.
- Generated docs: regenerate only from owning sources and review the diff.

## Live rollout and rollback

Capture scoped container/config/data baselines privately. Before live changes, quiesce affected writers, back up persistent state and restore into isolation using the original database image. Verify integrity and row/file counts. Preserve existing signing and encryption keys. Stage one unchanged ConvertX secret, render the actual Grove Compose and compare the complete effective service contract. Recreate only ConvertX with no pull and no dependencies. Check HTTP, account/file baseline, exact environment and restart behavior. Restore the verified original config/state if data checks fail. Remove only operation-created backup/restore copies after successful verification.

Account recovery is a separate user-operated step. Never bypass authentication or change password records in the database.
