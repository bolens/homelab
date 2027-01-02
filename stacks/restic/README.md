# Restic backups (cron)

Automated backups using [restic](https://restic.readthedocs.io/) running on a schedule, typically targeting an S3-compatible object store such as the `minio` stack in this repo.

The container uses the dedicated external `backup` network instead of the
shared application network. Attach the backup target, such as MinIO, to the
same network. Run results reach Prometheus as a Node Exporter textfile heartbeat;
the container needs no monitoring network.

**Website (restic):** https://restic.net
**Docs (restic):** https://restic.readthedocs.io/
**Image (mazzolino/restic):** https://github.com/djmaze/resticker

## Quick start

1. **Prepare** (copy template, set paths):

   ```bash
   ./prepare-stack.sh
   # or: cp stack.env.example stack.env
   ```

   Edit `stack.env` and set at least:
   - `RESTIC_REPOSITORY` (e.g. `s3:http://minio:9000/restic` when using the `minio` stack),
   - `RESTIC_PASSWORD` (encryption password; generate with `openssl rand -base64 32`),
   - `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` (S3 credentials),
   - `RESTIC_PATH_DOCKER`, `RESTIC_PATH_APPDATA`, and `RESTIC_PATH_MEDIA`
     (host paths to back up),
   - `RESTIC_METRICS_DIR`, an existing host directory for the run heartbeat,
   - and adjust `BACKUP_CRON` if needed.

2. **Initialize the repo (first run)**:

   ```bash
   docker compose --env-file stack.env up -d
   # Then inside the container (once per repository):
   docker compose exec restic restic init
   ```

3. **Run a manual backup (optional)**:

   ```bash
   docker compose exec restic restic backup /data/docker /data/appdata
   ```

4. **Let the scheduler run**
   - The container runs backups automatically according to `BACKUP_CRON`. Check logs with:

     ```bash
     docker compose logs -f restic
     ```

   Successful, incomplete, and failed backup runs update the run heartbeat.
   See [Run heartbeat](#run-heartbeat). The default daily schedule uses a
   26-hour grace period before `ResticBackupStale` fires.

## Application maintenance backups

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md): use normal
Restic snapshots of app data, including configuration, databases, caches, required
dumps and operational state. Include app-data binds outside the usual volume root.
Do not copy libraries, completed downloads or held original payloads into backup
trees or include them in maintenance snapshots. Verify media in place with hashes
and inventories.

Check the effective sources before invoking the image's `backup` wrapper. Its
fallback can select all of `/data`; a mounted media tree must not become an
accidental backup source. Use explicit app-data paths for a manual Restic command.
Local mode already excludes media. Record the actual snapshot ID, verify covered
paths and perform a bounded isolated app-data restore before relying on it.
After acceptance, remove database staging, disposable restores and obsolete
operation-owned artifacts. Keep normal Restic retention and unresolved evidence.

## Local backup disk

Use the optional override to write a new encrypted repository to a local backup
disk. Existing S3 backups remain untouched. The override retains the encryption
password from `stack.env` and does not migrate or delete old snapshots.

First verify the destination's mount identity, free space, and write access with
`findmnt -T /srv/backups` and `df -h /srv/backups`. Create the repository directory
only after verifying the intended backup disk is mounted. Compose refuses to
create a missing bind directory.

```bash
RESTIC_LOCAL_PATH=/srv/backups/restic docker compose --env-file stack.env \
  -f docker-compose.yml -f docker-compose.local-backup.yml up -d --pull never
```

Use this same override and host path for subsequent deployments. Starting the
base Compose file alone selects the original repository again.

Local mode backs up `/data/docker` and `/data/appdata` daily at 03:00 using the
image's six-field cron syntax. It excludes the retired MinIO volume, including its
old Restic repository, and the Restic cache listed in `local-excludes.txt`. The exclusion file also omits Kasm's inner
Docker `overlay2` layers, while retaining its named volumes, installation files,
and profiles. Kasm recovery requires recreating containers and obtaining their
images again. Changes stored only in excluded writable layers are not backed up.
It also excludes data its applications recreate: re-downloadable caches, models,
thumbnails and fetched artwork, and a retired service's migrated data. Only data
that cannot be recreated belongs in this repository; media relies on the
RAID-backed library. Review these exclusions and volume names for your host.
Media is not selected, and backup-on-startup is disabled so the first run can be
checked deliberately. The local-mode hook owns retention for every snapshot in the
repository, whichever host, job or person created it. After a complete backup it
groups snapshots by host and tags and keeps 7 daily, 4 weekly and 3 monthly
snapshots, plus the last 3, in each group. Overlapping recovery points count once.
Changing source paths do not split a job into new groups. Snapshots without a
scheduled tag are one-off recovery points: they expire after 30 days, even when
they are the only snapshot of their kind. This stack's own backups carry the
`scheduled` tag. List the tags of other recurring jobs that write here in
`LOCAL_SCHEDULED_TAGS`, or their history is cut to the one-off window. Failed or
incomplete backups do not delete snapshots.
Local mode clears `RESTIC_REPOSITORY_FILE` and forces
`SUCCESS_ON_INCOMPLETE_BACKUP=false`, overriding inherited environment settings.

Unused backup data is pruned at most weekly, after a complete backup, with at
most 1 GiB of pack data selected for repacking per run. Retention failures report
a failed run heartbeat. `LOCAL_KEEP_LAST`, `LOCAL_KEEP_DAILY`,
`LOCAL_KEEP_WEEKLY`, and `LOCAL_KEEP_MONTHLY` override the positive retention
counts. `LOCAL_ONE_OFF_KEEP_WITHIN` sets the one-off window in whole days. These settings apply only to the new local repository. The old S3
repository is preserved.

Retention counts do not impose a byte limit. Reserve at least 15% of the backup
disk for growth and maintenance, and compare free space with the largest recent
backup's added data. The post-backup maintenance hook reports a failed heartbeat
when less than 20% is free, after attempting retention and any scheduled prune.
Review exclusions and capacity at that point, before the reserve is exhausted.
Keep application data and database dumps in scope.
Do not apply object-store expiration rules to Restic pack files.

```bash
docker exec restic backup
docker exec restic restic snapshots
docker exec restic restic check
```

Verify a restore into a new temporary directory before relying on the new
repository. Keep the repository password separately backed up. Restoring the
original Compose deployment returns the scheduler to S3, provided that backend
is available. Neither direction removes either repository.

## Consistent source snapshot (Btrfs)

Restic reads `/data/appdata` for several minutes while databases keep writing,
so a plain local backup can capture a database's files at different moments.
Such a copy is not even crash-consistent and may not start after a restore.
On a host whose Docker volumes are on Btrfs, layer
`docker-compose.source-snapshot.yml` after the local-backup override. The
scheduled backup then reads one atomic read-only snapshot. Restoring it is like
recovering from a power loss, which PostgreSQL, MariaDB, MongoDB, SQLite (with
its WAL files) and Redis/Valkey handle. Keep native dumps where an application
offers them; they remain the better restore path across major versions.

Install the host side as root. Set `RESTIC_SOURCE_SNAPSHOT_FS` (the mounted
Btrfs filesystem), `RESTIC_SOURCE_SNAPSHOT_SUBPATH` (the volume directory inside
it) and `RESTIC_SOURCE_SNAPSHOT_ROOT` in `/etc/default/restic-source-snapshot`
when they differ from `/srv`, `docker-volumes` and `/srv/.restic-source`:

```bash
install -m 755 source-snapshot/restic-source-snapshot.sh /usr/local/sbin/restic-source-snapshot
install -m 644 source-snapshot/restic-source-snapshot.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl start restic-source-snapshot.service
systemctl enable --now restic-source-snapshot.timer
```

Run the service once before recreating the container, because Compose refuses
the missing bind sources. The timer runs at 02:55, before the 03:00 schedule.
Each run snapshots the whole filesystem, replaces the previous snapshot and
bind-mounts its volume directory read-only at `RESTIC_SOURCE_SNAPSHOT_ROOT/appdata`.
It then restarts the idle container named by `RESTIC_SOURCE_SNAPSHOT_CONTAINER`
(default `restic`), because a container keeps the mount it started with, and
checks that `/data/appdata` is the new snapshot before writing the stamp. It
refuses to run while a backup holds the container's lock or any `restic` process,
including one started with `docker exec`, runs in the container. Snapshot paths,
exclusions and retention groups are unchanged. One snapshot is kept between runs. It holds
the space of data deleted or rewritten since then, so keep a day of churn free.

`source-snapshot-guard.sh` runs as `PRE_COMMANDS`. It fails the scheduled backup
when the stamp is missing or older than `RESTIC_SOURCE_SNAPSHOT_MAX_AGE` seconds
(default 6 hours), when `/data/appdata` is not the recorded snapshot, or when it
is empty. After a reboot, `/data/appdata` stays empty until the next snapshot.

`/data/appdata` no longer shows live data. Before a manual maintenance backup,
quiesce the affected writers, run `systemctl start restic-source-snapshot.service`
(it restarts the container), and check `/etc/restic/source-snapshot/snapshot.env`. Otherwise
a manual `restic backup /data/appdata/...` saves the last scheduled snapshot.
Only `/data/appdata` is snapshotted; other sources are still read live.

## Arcane deployment

Create an Arcane project from Git with your repo URL and Compose path (e.g. `stacks/restic/docker-compose.yml`). In the project environment, set all required vars including `RESTIC_PATH_DOCKER` and `RESTIC_PATH_MEDIA` to absolute host paths (e.g. `/srv/docker`, `/srv/media`). Ensure MinIO is deployed and the `restic` bucket exists.

## Configuration

| Item        | Details                                                                 |
| ----------- | ----------------------------------------------------------------------- |
| **Type**    | CLI / cron-only stack (no web UI, no Caddy, no host ports)             |
| **Image**   | `mazzolino/restic:latest`                                              |
| **Network** | Isolated `backup` network only                                          |
| **Storage** | Read-only backup sources at `/data/{docker,appdata,media}`; persistent cache at `/cache`; writable run heartbeat at `/metrics`; backup data in the remote repository |

## Key environment variables

Set these in `stack.env` (see `stack.env.example` for comments and examples):

- `RESTIC_REPOSITORY` – Repository URL, e.g. `s3:http://minio:9000/restic`.
- `RESTIC_PASSWORD` – Required encryption password. Generate with `openssl rand -base64 32`.
- `RESTIC_CACHE_DIR` – Fixed at `/cache`, backed by the `restic_cache` volume.
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` – S3 credentials for the backup target (e.g. MinIO).
- `RESTIC_PATH_DOCKER` – Repository and Compose files; defaults to `/srv/docker`.
- `RESTIC_PATH_APPDATA` – Docker named-volume data; defaults to
  `/srv/docker-volumes`.
- `RESTIC_PATH_MEDIA` – Shared media tree; defaults to `/srv/media`.
- `BACKUP_CRON` – Cron schedule, default `0 3 * * *` (daily at 03:00).
- `RESTIC_METRICS_DIR` – Host directory for `restic_backup.prom`; defaults to
  `/var/lib/restic-metrics`. It must exist; Compose does not create it.
- `TZ` – Optional timezone for logs and cron.

## Run heartbeat

`write-metrics.sh` runs after every backup and writes `restic_backup.prom` to
`RESTIC_METRICS_DIR`: the last status, the last run time and the last success
time, which survives failed runs. It holds no credentials. Point Node Exporter
at it with a relative link inside the textfile collector directory, so the
container never gets write access to other metrics:

```bash
sudo install -d -m 0755 /var/lib/restic-metrics
sudo ln -s ../../restic-metrics/restic_backup.prom \
  /var/lib/node_exporter/textfile_collector/restic_backup.prom
```

The [Prometheus uptime rules](../prometheus/uptime/README.md) alert with
`ResticBackupFailed` after a failed or incomplete run, and with
`ResticBackupStale` when no run has succeeded for 26 hours. Former deployments
that pushed to Uptime Kuma can delete the `UPTIME_KUMA_RESTIC_PUSH_TOKEN`
assignment and its Infisical key, and detach the `monitoring-push` network.

## Notes

- This stack assumes you have an S3-compatible backend (e.g. the `minio` stack) reachable on the `backup` network. For shared MinIO setup and one-time checklist, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
- Restores are performed via the CLI inside the container, e.g.:

  ```bash
  docker compose exec restic restic restore latest --target /restore
  ```

  Adjust target and paths to match your use case.
- Raw application-data backups read live files and are not crash-consistent.
  Use the [Btrfs source snapshot](#consistent-source-snapshot-btrfs) or each
  database stack's dump procedure for a consistent database backup.

## Verify the mounted repository from the container

A successful host mount unit does not prove an older container sees that filesystem. Compare host and container reads of the existing repository's `keys` and `snapshots` directories. If the host is readable but only the container returns I/O errors, investigate a stale bind mount across automount activation before treating the disk as lost. Never initialize a replacement repository or create a local directory over a missing mount.

With no backup running and `RUN_ON_STARTUP=false`, record the current image, environment and snapshot IDs through a fresh read-only mount. Stop the scheduler, back up and verify its complete cache/configuration in an isolated copy, then start the same container to refresh its mount namespace. Verify native repository reads and the exact snapshot ID set. Preserve its schedule, retention, exclusions and heartbeat settings, and do not trigger a backup as part of this mount repair. If fresh host reads fail too, stop here and diagnose storage instead.

## Secrets manager delivery

Stage the existing `RESTIC_PASSWORD` and storage access credentials from Infisical in a mode-0600 local cache before deployment. Verify exact read-back and the complete effective Compose model before removing old env assignments. Keep the owning local-repository overrides, source mounts, schedule, and retention settings. Existing root-only overrides retain their permissions, so configuration rendering may require the same privilege as deployment. Preparation does not retrieve or rotate credentials.

Retain an independent recovery copy of the repository encryption password. Do not make recovery depend on starting Infisical or reading the encrypted repository first. Startup uses the staged cache locally. Verify repository access and a bounded restore after delivery changes. Credential extraction does not authorize a new backup, retention run, prune, repository migration, or snapshot deletion.
