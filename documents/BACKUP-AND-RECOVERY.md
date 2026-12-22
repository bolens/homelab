# Backup and recovery

Use the existing Restic repository and application-data backup flow for live
maintenance. Back up app data, not media. This applies to image updates,
configuration repairs, catalog changes, author additions, edition reviews and
wanted-list synchronization. Read the affected stack's persistence contract and
[Restic instructions](../stacks/restic/README.md) before running a backup.

## Scope and ownership

Protect configuration, databases, caches, credentials required for recovery,
application-local bind data and operational state such as catalog queues and
synchronization maps. Include dependent databases through an application-consistent
backup or dump. Explicitly include app-data binds outside the usual volume root;
a successful backup that omitted one is incomplete.

Media libraries, completed downloads and held original payloads are outside the
backup scope. Do not copy them into per-operation backup trees, restore drills,
archives or Restic snapshots. Back up only data that cannot be recreated:
databases, configuration, user uploads and operational state. Re-downloadable
caches, models, thumbnails and fetched artwork are excluded; artwork a user
uploaded stays in scope. The actual books, comics, audio and video are media and
rely on the RAID-backed library, not Restic. For routine image-only
maintenance, leave mounted libraries and downloads untouched: do not enumerate,
scan, hash or read sample files, and do not attach these mounts to restore drills.
Validate catalog associations and reading state through app-data databases and
metadata APIs. Preserve the production mount definitions and access modes.

Separately authorized media work may require in-place inventories and hashes.
Use reviewed operations that preserve originals and refuse overwrite. Do not
remove unresolved originals while cleaning completed work.

Use the existing repository, credentials and retention owner. Verify mount
identity, repository readability, source paths, exclusions and available space.
Never create a directory over a missing remote mount, initialize a replacement
repository, rotate its password or change retention to make a backup pass.
Backrest's read-only browser is not a competing backup scheduler. Inspect an
externally stopped service before any lifecycle action.

## Before a mutation

1. Record images, configuration, database/schema versions, record counts,
   settings and application-data baseline. Media baselines apply only to separately
   scoped media work. Reuse valid verification receipts
   for the same frozen operation; do not repeat a full backup for every lookup
   or unchanged continuation.
   For a scoped file backup whose paths differ from the routine job, inspect
   compatible parent-snapshot selection before the maintenance window to avoid
   rereading unchanged caches. Still create and restore-verify a fresh consistent
   recovery point; an incremental parent alone is not preservation proof.
2. Make app data consistent. Use supported online database snapshots/dumps or
   quiesce only affected writers. Small database staging files are acceptable;
   recursively cloning all app data or media into a parallel backup tree is not.
3. Run a normal Restic backup in the existing repository with explicit,
   app-data-only sources. The local Restic stack selects `/data/docker` and
   `/data/appdata`; additional configured sources must also be reviewed. Where
   the Btrfs source snapshot is enabled, `/data/appdata` is the last snapshot:
   refresh it with `restic-source-snapshot.service` after quiescing writers. Do not
   select `/data`, `/data/media`, library roots or download roots. Run the image's
   `backup` wrapper only after checking its effective source list and hooks;
   otherwise use the existing Restic CLI with the exact app-data paths. Do not
   duplicate an already running backup or bypass repository locks.
4. Record the actual snapshot ID, timestamp, source paths and successful exit.
   Verify that every required app-data path and consistent database dump is in
   that snapshot. A directory copy, an old cleanup receipt or a healthy container
   is not this proof.
5. Restore the affected app data, or a justified bounded recovery sample, into
   fresh private scratch storage. Compare hashes and permissions, check SQLite
   integrity with its required companions, and verify database dumps through a
   disposable restore on a compatible engine. Record coverage and gaps. File or
   database checks alone do not establish a full isolated-service recovery drill.

Keep staged dumps outside Restic's cache namespace and verify each required file;
a declared snapshot source path does not prove that its contents were included.
Database restore helpers must retain the native entrypoint, configuration,
extensions, data-directory ownership and required shared memory. Wait for the
final server after initialization: a readiness probe can reach the temporary
bootstrap server before it shuts down. For layered remote mounts, select the
expected filesystem and source explicitly; an automount record can appear first.

Keep credentials and restored private data out of Git and tool output. Retain
independent recovery access to the existing repository password. Do not make
recovery depend on reading the encrypted backup first.

For read-only lock inspection, use `restic --no-lock list locks` and
`restic --no-lock cat lock <id>`. The list command returns lock IDs, not JSON,
even with the global `--json` flag. A lock can disappear between those reads
when another operation finishes. Refresh the list instead of removing a lock.
Wait for an active scheduled backup before starting another backup. Retention
groups snapshots by host and tags, so give each operation's snapshots a stable
operation tag and reuse it across retries. Temporary staging paths and receipt
names can vary. A one-off snapshot expires 30 days after it is taken unless the
operation still needs it; copy a recovery point that must outlive that window
into the owning project's records instead of tagging it as scheduled. A new
recurring job that writes to the shared repository must add its tag to the Restic
stack's `LOCAL_SCHEDULED_TAGS`.

Complete restored-file byte, mode and owner comparisons before opening any SQLite database. Even a read-only SQLite connection can create or modify WAL/SHM companions in the disposable restore. Run database readability checks only after that immutable comparison pass, and never against the frozen live source. Safe tar extraction filters may add owner-write permission to read-only Git objects and strip ownership. Restore the recorded safe modes and numeric owners explicitly in the isolated tree, then verify them. Preserve strict hashes and source witnesses rather than weakening assertions to match extraction defaults.

## Apply and verify

Apply only the authorized change. Preserve unrelated services, settings, profiles,
manual pauses, metadata holds and original payloads. Before a download import or
queue cleanup, verify the real file and destination; a filename or metadata header
alone is not identity proof. Prevent unreviewed imports from overwriting existing
media. Restore temporary writer pauses to their recorded original state.

Check application behavior, app-data records, databases, settings, accounts and
operational state. Image-only verification leaves mounted library contents alone;
use app-data-only restored fixtures. Media inventories/hashes belong to separately
scoped media work. On application-data failure, stop the affected writer and restore
the verified Restic snapshot with the prior compatible image and configuration.
Keep failures and uncertain verification explicit. App-data recovery does not
recreate media that was not backed up.

## Completed-operation cleanup

After success or verified rollback, remove only disposable material owned by that
completed operation: database staging, isolated restores, extracted review content,
cloned tools and superseded ad hoc backup trees. Include older leftovers for the
same completed item after checking its completion proof and dependencies. Use the
owning UID on shared storage; do not change global permissions or ownership.

Retain compact final receipts, snapshot IDs, unresolved original payloads, pending
metadata evidence and scripts or sources used by a live helper. Do not delete a
whole historical operation directory merely because it contains a completion
marker: current queues and active work may still reference evidence inside it.
Do not sweep unrelated operations, active worktrees or live application directories.

Before removing an operation folder, check that no running Compose project still
reads from it. Compose records each project's files in container labels
(`com.docker.compose.project.config_files` and `...environment_file`), and a
missing file stops the next recreate even while the containers keep running.
`scripts/check-compose-inputs.py` lists those projects read-only; run it as root
with `--all --verify-hash` after a cleanup and expect zero. A project counts as
covered when its recorded files exist or when an owner directory (by default
each Arcane project under the manager's data volume, or `--owner-root DIR` for
standalone owners) renders the same per-service config hashes as the running
containers. Rebuild an uncovered project in its owner before deleting the
folder, as in the [Arcane runtime-cache guidance](../stacks/arcane/README.md).

The guard also checks bind-mount sources, because an owner file names the same
paths: a deleted secret file there makes the next recreate mount an empty
directory instead. It reports a missing source under an unmounted `/etc/fstab`
share as `unmounted`; restore the share rather than creating the path. Inputs
that still exist inside a dated operation folder (`*-YYYYMMDD`) are listed as
warnings, since that folder's cleanup would break them; `--strict` makes them
fail. Move such caches to a durable private path or into the owner project
before the cleanup.

Restic snapshot retention and pruning remain with the existing backup owner and
its configured policy. Cleaning task artifacts does not authorize manually
forgetting encrypted recovery points. Record removed paths and reclaimed space,
plus the unresolved material deliberately retained.
