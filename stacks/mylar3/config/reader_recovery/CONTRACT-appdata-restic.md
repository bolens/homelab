# App-only Restic recovery

This contract replaces full-tree preservation in the configured Root recovery
routes. The transport implementation alone grants no backup, reader-stop,
publication, restart or cleanup authority; the owning route grants those.

The fixed retained-pack policy v4 and standalone policy v3 implement the host
transport. Standalone keeps its four original source roles but sends only Native
and reader app data to Restic. Its selected retained source and existing target
remain in place. The original standalone observation type, complete SQL proof,
snapshot and restored-node descriptors continue through terminal verification
and body retirement. Legacy copy fixtures retain their default interface and
provide no configured live backup proof. The configured archive route implements
this contract as described in [Archive route](#archive-route) below.

The pure scope profile derives
the three app trees and exact effective configuration references from original
inspections and bytes. Before backup, its caller must check both configuration
references against the held original frame and actual pinned app-data classifier.
Lexical tree membership does not establish selection. An external Worker file
uses the exact fourth-file scope, including its original reference checks.

The Reader restore projection borrows only the genuine restored database and
present WAL/SHM descriptors. It exposes those exact leaves through read-only
binds over an empty, separately owned skeleton outside writable scopes. It does
not expose Native state, Worker configuration or the repository.

The archive Parent owns the Native pause itself. `native_pause()` and
`native_release()` record each command's time window before issuing it through
the Parent's scoped engine, so a pause whose ACK is lost can still be released.
While the pause is held, `continuous()` expects the original incarnation in its
paused state, and `events()` accepts Native `pause` and `unpause` only inside
those owned windows, in order and with matching counts. Any other Native
transition holds the operation.

## Source coverage

The owning Parent retains its complete original source census, hashes, metadata,
aliases, namespaces and physical custody through final acknowledgement. It owns
writer exclusion and a consistent database boundary. Native configuration,
worker state and the complete effective reader configuration remain separate
roles. Standalone backs up the complete Native `/config` mount, including app
files outside DATA. Nested Native or Reader `/config` mounts hold until their
effective multi-origin source coverage has a reviewed profile. Its effective configuration must belong to that original
source census. Reader state stays host-only during Native directory-successor
checks and remains in the complete terminal preservation frame. The retained-pack profile selects an external Worker configuration through an
explicit v2 file scope when it lies outside the three app-data trees. This scope
names the exact original bounded JSON object and restores only
`worker_configuration/configuration.json`. It never enumerates or backs up the
source parent directory. The same original full signature, hash, attributes and
restored-file descriptors stay in the genuine backup observation through terminal
closure. Files already covered by a tree must survive its app-data classifier.
Nested mounts below the Worker state root hold. Archive recovery also retains its actual original and
custody archives.

Back up configuration, databases with required companions, operational controls
and application caches. Exclude library files, completed downloads and held
book/page payloads from Restic and disposable restores. Hash those originals in
place. Native metadata artwork remains application data. A media exclusion
changes storage coverage, never source admission or preservation obligations.
Unknown file kinds, escaping links and unsupported metadata hold the operation. Unknown Native archives also hold. A diagnostic carepackage requires its bounded complete app-member schema and content checks.

## Retained-pack preliminary capacity

The retained-pack preflight samples unpaused application trees for capacity. It
freezes the fixed role/root/kind inputs before callbacks and keeps strict Native
and Worker configuration refs, hashes and parent identities separately. It
traverses held directory descriptors without following links. Each regular file
has fresh metadata, a joined no-follow descriptor, the actual payload classifier
and a full-signature close. Only supported local app-file links are accepted.
Directory namespaces and timestamps may evolve between samples. Replacement,
unsupported nodes, permission errors and drift during an individual read hold.

The fixed sample is bounded by its original deadline, 100,000 encountered nodes,
512 GiB of app-plus-media bytes and 4 GiB per app file. Media is sampled from its
header without imposing the app-file size ceiling. Roots have at most 32 path
components and traversal has at most 64 descendant levels. It returns aggregate
preliminary sizes only, with no source frame, preservation proof or backup
authority. Evolving namespaces can undercount or double-count current content.
The genuine paused factory still captures the complete original source and SQL
boundary, checks fresh app-data and scratch capacity, and verifies the actual
Restic snapshot and independent restore. An insufficient fresh capacity check
spends the attempt and follows its existing failure path. A sample never grants
backup-ready, member action, reader resumption or replay.

## Repository and restore

Use the existing Restic owner, credentials and repository. The first supported
Root profile uses the existing container named `restic`, its original immutable
container identity and local `/repository` mount. Bind its image, process,
configuration and mounts before use. This profile does not initialize a
repository, alter retention, copy credentials or create a replacement mount.
Remote repository backends require their own reviewed lifetime witness.

Stream only enumerated app files and a bounded source index to the existing
Restic CLI. Do not stage a plaintext full-tree backup. Respect repository locks
and the original operation deadline. Record the actual successful snapshot ID,
unique operation tag, exact artifact path, size and SHA-256. A partial stdin
snapshot, caller JSON or historical restore receipt supplies no owning proof.

Independently read the app artifact back from that exact encrypted snapshot.
Restore into an exclusively created private location outside every live source.
Accept only the exact ordered regular-file members and source index. Freeze the process-local selection before codec callbacks. Independently decode persisted index bytes and compare them with that original selection. Never use
archive extraction paths or follow archive links. Recreate only enumerated
directories and supported local application links. Retain born file and directory descriptors across metadata changes, inventory and SQL callbacks. Use held parent descriptors for exclusive creation and retain original output ancestry across backup. Verify the complete restored
namespace, hashes, independent file identities, attributes and every required
database through detached SQL scratch. No media bytes may appear in the restore.

One encrypted Restic snapshot and one independent app-data restore replace the
old pair of plaintext full copies. Bind the actual encrypted snapshot file and
its original repository ancestry through final closure. A directory named
`backup` or a healthy application is not encrypted recovery proof. Do not present
an app-only restore as a full-media copy or a full isolated-service recovery drill.

## Owning integration and completion

The archive Reader binder accepts only the genuine app-data backup and its
genuine Reader-only restore projection from the same operation. Its exported
current and restored database pairs retain their original paths, full identities
and hashes. The SQL observations contain schema fingerprints and complete table
counts and row digests. They do not contain the detailed column, index and
foreign-key schema model. Producers must name these facts accordingly.
The binder retains Root-only snapshot, restore and skeleton descriptors through
its final closure. Exported JSON cannot recreate that binding. Its facts grant
no backup, lifecycle or publication authority and prove no Native or Worker
successor preservation; the archive Parent and producer own those.

Only the original source-backed factory may publish its existing typed,
process-local backup observation after all checks pass. Seal the app selection,
excluded-media census, snapshot and restore witnesses with the complete original
source and primitive callable registry. Final closure must check these same
witnesses without receipt hydration, deadline renewal or expected-state rebasing.
Keep source-backed SQL, alias, namespace, terminal and reader-preservation checks.

Changing storage coverage requires matching producer, consumer, installation,
profile and source pins. Neither an ordinary Native rollout nor a standalone
transport test establishes this integration. Qualify the actual filesystem and
Restic path before a fresh configured owning attempt. Never replay a spent nonce.

`scripts/qualify-mylar-restic.py --context <engine>` runs the genuine transport
against the Restic image pinned in `stacks/restic`, with a disposable repository
and synthetic data. It covers backup, dump, restore, a forgotten snapshot, an
existing lock, a restart mid-backup and a stale lock. It qualifies the Restic
version and filesystem type, not the live repository or Root custody. Run it
after changing the transport or the Restic image pin.

After verified completion, retain compact receipts and the actual snapshot ID
privately. Remove disposable app restores, SQL staging and obsolete operation
backup copies. Preserve unresolved originals, durable failure histories and
active source suppliers. The Restic owner retains its normal snapshot policy.
Task cleanup never authorizes `forget` or `prune`.

## Archive route

A configured archive plan (version 13) selects this route with
`appdata_backup` (the profile above) and `appdata_sources`, the installed
copies of the five Root helpers: profile, retained-pack transport, Restic
primitives, Reader restore projection and Reader binder. The installer ships
them as host-only sources beside the Parent. The Parent accepts only the
reviewed hashes in `APPDATA_HOST_SOURCE_PINS` and loads each from its
descriptor-checked bytes. The plan may run at most the transport's
`BACKUP_SECONDS` (1800), because the backup's custody, which path mapping and
final closure recheck, lasts that long. Without `appdata_backup` the full-copy
child backup runs unchanged.

The Worker must be created but not running for the whole operation, in either
its default or its `--packs-only` mode. Before admission, recreate a running
Worker with the stack's own Compose files and
`docker compose up --no-deps --no-start --force-recreate comic-normalizer`.
Without `--no-deps`, Compose can also recreate the Reader and leave it stopped.
Without `--force-recreate`, a running Worker keeps running. The Parent never
stops the Worker.

1. Before the Reader stops, the Parent derives the three app scopes and any
   external Worker configuration file. It checks both configuration references
   against their current files and the actual classifier, and binds the
   existing Restic owner.
2. After the Reader stops, the Parent writes `native-pause-intent.json`, pauses
   Native, runs the transport and checks that the Restic owner is unchanged. It
   checks both configuration references against the backup's own source frame,
   then releases the pause even when the backup fails. The unpause uses its own
   bounded timeout, so a backup that fails at the operation deadline still
   releases Native.
3. The restore projection exposes only the restored Reader databases and their
   present WAL/SHM leaves, read-only at `/_reader_restored_v2`. Children receive
   these extra mounts, and no writable child mount may alias the backup or the
   projection, judged by each mount's effective write flag. The Parent's path
   mapping resolves the genuine restore directory through frozen projection
   paths; the projection itself is rechecked when child mounts are built and at
   final closure.
4. The Reader binder exports `archive-reader-restic-facts-v2`. The Parent
   writes the facts as the `backup_manifest` control. The producer checks the
   current and restored database pairs against them on disk, computes the schema
   from restored copies, and emits the same eight control roles. Their kinds are
   `archive-restic-reader-table-observation`, `archive-restic-appdata-observation`
   and `archive-restic-restore-ACK`, each carrying the snapshot binding and
   `media_copies: 0`. The producer refuses facts on a full-copy plan and a
   full-copy backup on a Restic plan.
5. Before resuming the Reader, final closure rechecks the binder, which rechecks
   the snapshot and restore witnesses. Their file stamps, directory stamps and
   namespaces join the final file, directory and census vectors.
6. After `complete.json`, the Parent writes `appdata-receipt.json` with the snapshot
   ID, artifact hash and facts hash. It then releases the projection and removes
   the disposable restore and skeleton. A cleanup failure is recorded in
   `appdata-cleanup-held.json` when it can be, and leaves the files for review;
   it never changes the completed outcome. Cleanup never runs `forget` or
   `prune`. If the Restic owner forgets the snapshot before final closure, the
   operation holds.
   Do not start an operation near the Restic schedule: the host's
   `restic-source-snapshot` restarts the owner's container. It refuses while a
   `restic` process runs there, but not in the short gaps between this route's
   Restic commands, where a restart makes the operation hold. A killed
   `restic` leaves its repository lock, so the next operation also holds until
   the operator confirms no Restic process is running and runs `restic unlock`.

The live route still needs the qualification above: the real filesystem, the
Restic repository and a fresh owning operation.
