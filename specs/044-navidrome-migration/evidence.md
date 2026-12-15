# Navidrome migration evidence

Status: complete. Runtime acceptance, destination restore verification,
deployment ownership, recurring backups and cleanup passed.

## Recovery and preservation

The initial app-data-only Restic snapshot restored in isolation with every
application file hash, ownership and permission matching. SQLite integrity and
stable native-record comparisons passed. A consistent Infisical database dump
restored on an isolated compatible engine with all 785 table counts matching.
Exact snapshot IDs and private source paths remain in restricted receipts.

After a verification rollback, a fresh native-path snapshot preserved the resumed
source state. Its isolated restore covered every changed application file, the
database, twelve unchanged file samples and configuration. Unchanged app-data
files had already passed the complete initial restore. SQLite integrity and
record comparisons passed again. No music entered either backup.

The music baseline covers indexed paths, file sizes and modification times, plus
twelve representative complete-file SHA-256 hashes. This is bounded content
verification, not a full-library checksum or a media backup.

## Credentials and release

The two Last.fm environment fields are empty. There were no nonempty environment
credentials to import. A dedicated Infisical production project holds exact
copies of two native signing properties and existing integration-session
recovery data without rotation. Native database state remains required.

An empty owner-only environment cache and its fingerprint pass offline rendering
on Grove. The public helper accepts an empty integration cache or a complete
Last.fm credential pair, rejects incomplete pairs and excludes native recovery
fields from the container environment.

The installed 0.64.2 release matches the
[latest upstream stable release](https://github.com/navidrome/navidrome/releases/tag/v0.64.2)
checked during the operation. The destination uses the same verified immutable
registry digest and upstream revision. Docker engines report different local
index/platform image IDs, so identity checks use the registry digest and revision.

## Runtime checks

The isolated Grove rehearsal had no external network, published ports or music
write access. Existing authenticated audio range bytes matched the source, stable
native records matched and SQLite integrity passed.

Final runtime acceptance preserved all three users, 86,463 indexed tracks and
73 playlists. Stable native records, SQLite integrity, indexed media inventory
and all twelve representative full-file hashes match the frozen source.
Authenticated audio bytes match on the private host route, the existing public
HTTPS address, and both former internal Docker service-name paths.

The Bamboo application is stopped with automatic restart disabled and its
networks detached. Its original data remains unchanged. A restricted TCP relay
preserves the service name and original network addresses without publishing a
Bamboo host port. Grove publishes only the intended private IPv4 transport
socket. Kernel listener inspection confirms that binding. External WAN denial
was not independently tested.

The final app-data snapshot restored through an isolated streaming verifier.
Every archived file hash and metadata entry matched, and the consistent native
database passed integrity and record-count checks. Existing Restic retention
remains unchanged. The recurring helper explicitly selects active data and
deployment configuration, excluding disposable migration staging.

The final Grove-owned recreation preserved native records, environment values,
process settings, mounts and resource limits. Actual Compose labels now point to
the on-host private deployment source. Health and authenticated private/public
playback passed afterward. The daily app-data backup timer is active at 03:30
America/Denver with up to five minutes of delay and retry on repository activity.

Cleanup removed 8.73 GiB of local disposable restores, database staging, raw
credential review files and unused helpers, plus remote migration staging and
the obsolete target clone. Compressed preservation evidence, compact receipts,
required runtime caches and active backup suppliers remain private. The stopped
Bamboo instance, original data and encrypted recovery snapshots remain intact.
No Restic snapshots were forgotten or pruned.

## Repository validation

- Seven focused tests pass, covering literal credentials, native recovery-field
  exclusion, optional credential pairs, offline fingerprint/shadowing checks,
  private files, idempotent preparation, missing music storage and private port
  binding.
- YAML, shell syntax, targeted Markdown and whitespace checks pass.
- `make validate` passes. Its Compose renderer skips one generated bundle. Two
  pre-existing preparation warnings concern optional examples in other stacks.
- A synthetic online SQLite backup and streamed isolated restore pass for the
  destination backup helper.

No Git commit, push or merge has been performed in the existing mixed checkout.
