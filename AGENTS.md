# Agent guidance

[Documentation](documents/README.md) maps architecture, deployment, state, and document ownership.

For stack behavior or configuration changes, read [.specify/memory/constitution.md](.specify/memory/constitution.md),
the target stack's [README.md](README.md), and its tracked contract files: Compose,
environment example, metadata, preparation, and ingress examples. Follow their
tracked dependencies. For prose-only edits, read the affected documentation and
the tracked sources needed to verify its claims. Use [CONTRIBUTING.md](CONTRIBUTING.md) and
[RELEASING.md](RELEASING.md) for validation and delivery. Each stack is an independent public,
portable example; local stack documentation overrides nearby conventions.

- Preserve unrelated work. Change every affected contract surface together:
  Compose, `stack.env.example`, `stack.yaml`, preparation, ingress example, and
  README.
- Keep runtime secrets and ignored live configuration out of output, Git, and
  committed examples. Use placeholder values in examples. Access live
  configuration only for requested operational work under the workflow below.
- Validation is read-only by default. Do not pull, start, stop, recreate, or
  deploy containers without explicit operational authorization. Never use
  `docker compose down -v` routinely.
- On Arch systems with Polkit available, use `pkexec docker <args>` when direct
  Docker socket access is denied, or when the user requests it. If the sandbox
  reports `pkexec must be setuid root`, retry the scoped command through the
  normal sandbox escalation mechanism. Keep the same operational authorization
  limits; privileged access does not expand the task's scope.
- Deploy live stacks through Arcane by default, on both bamboo and grove: one
  private Arcane project per deployment under the host's Arcane projects
  directory. Use standalone Docker Compose only when a stack cannot be owned
  by Arcane, and record why next to its Compose files. Current exceptions are
  Arcane itself (manager and agents), NetBird and grove's DNS stack, because
  Arcane and private access depend on them. See the project guide's
  [deployment ownership](.specify/memory/project-guide.md#deployment-ownership-arcane-first).
- Stacks always run on the host's rootful Docker daemon (`default` context,
  `/var/run/docker.sock`). The workstation's rootless daemon (`ci` context,
  `$XDG_RUNTIME_DIR/docker.sock`) is only for disposable tests and CI image work.
  Never deploy, inspect, or recover a stack through it, and never point
  `DOCKER_HOST` at it while doing stack work.
- Default to [local Harbor HTTPS](stacks/harbor/README.md#maintenance-endpoint)
  for registry maintenance, including image publication, inspection and cleanup.
  Use `harbor.local` with certificate verification. Preserve public pull references
  for isolated runners and check access from the consuming network.
- For NAS or shared-mount repairs, follow the project guide's
  [storage identity and fleet rollout guidance](.specify/memory/project-guide.md#nas-media-identity-and-shared-mount-repairs).
  Distinguish a missing mount from missing files and stale container handles;
  preserve media paths and the original running/inactive sets.
- For GPU passthrough or playback recovery, follow the project guide's
  [handoff and client verification guidance](.specify/memory/project-guide.md#gpu-handoff-and-playback-recovery).
  Verify driver, container, application and client behavior separately.
- Do not create bind-mount directories when a missing remote mount could be the
  cause. Treat ports, privileges, host networking, Docker socket, devices, GPU,
  and public ingress as security-relevant contract changes.
- Preparation follows [documents/PREPARATION-STANDARDS.md](documents/PREPARATION-STANDARDS.md), is idempotent,
  preserves existing runtime config, avoids value disclosure, and does not
  start containers.
- Do not hand-edit generated catalog/topology content. Regenerate from source
  and review the complete diff.
- Use focused validators, then `make validate`; reserve
  `make validate-changed BASE=<rev>` or `make ci-local` for appropriately broad
  work. Report optional-tool skips accurately.

## Live configuration and updates

Use the configured SSH host aliases for routine administration, following the
[remote-access guidance](.specify/memory/project-guide.md#remote-host-access).
Keep an independent recovery transport for operations that stop the preferred VPN.
For grove services, follow the
[single-service change guidance](.specify/memory/project-guide.md#single-service-changes-on-grove).

A request to update or repair a live service authorizes the necessary scoped
configuration access and lifecycle actions. Do not request a separate exception
for that access. Repository-only work and validation remain read-only.

1. Record the current image, configuration, data locations and application-data
   baseline. Use the existing Restic repository for application-data backups:
   configuration, databases, caches, required database dumps and operational state.
   Follow [Backup and recovery](documents/BACKUP-AND-RECOVERY.md). Quiesce affected
   writers or use application-consistent database snapshots/dumps.
2. Verify the actual Restic snapshot ID and covered paths before updating. Restore
   app data to an isolated location and check completeness, hashes and database
   readability. Do not proceed if verification fails. Do not create ad hoc full
   backup trees or backup copies of media, libraries, completed downloads or held
   payloads. Routine image-only maintenance is app-data-only: keep library and
   download mount definitions unchanged, and do not enumerate, scan, hash or read
   sample files from those mounts. Do not attach them to restore drills. Library
   diagnostics or media changes require a separately scoped request.
3. Apply the requested update, preserving unrelated settings and data.
4. Verify service health and application behavior, then compare app-data records,
   database integrity, settings, accounts and operational state with the baseline.
   Verify mount definitions without accessing library contents. A healthy container
   alone does not prove application-data preservation.
5. If application data is missing or corrupted, stop the affected writer and
   restore the verified Restic app-data snapshot with its prior compatible image
   and configuration. Verify recovery before resuming. Retain the recovery point
   and report any inconclusive verification; do not claim media recovery from an
   app-data-only backup.
6. After verified completion, remove operation-owned database staging, disposable
   restores, extracted review files, cloned tools and obsolete ad hoc backup
   copies, including older leftovers for that completed operation. Keep compact
   final receipts, unresolved original payloads and evidence or suppliers still
   needed by active work. Preserve the Restic owner's normal snapshot retention;
   do not manually forget/prune snapshots as task-artifact cleanup. Report what
   was verified, removed and retained.

## Planning and evidence

Use the [project guide](.specify/memory/project-guide.md) and
[constitution](.specify/memory/constitution.md) for substantial changes. The guide
owns Spec Kit scope, retained history, retrospective requirements, and acceptance
evidence. Prose maintenance uses the normal repository workflow.

## Context and handoffs

- Search before reading. Use bounded source excerpts for exploratory reads over
  350 lines, and inspect required guidance and actual source before editing.
- When delegation is permitted, assign a bounded question or output, paths, and
  check. Return source locations, changes, and verification gaps for final review.
- Keep durable corrections in the [project guide](.specify/memory/project-guide.md)
  or owning contract. Replace superseded advice and read it before reuse.
  Temporary progress belongs in task notes. Preserve existing authority rules.
