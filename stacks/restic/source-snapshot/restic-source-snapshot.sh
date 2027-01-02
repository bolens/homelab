#!/bin/bash
# Host-side helper for docker-compose.source-snapshot.yml. Run as root shortly
# before the Restic schedule. It takes one atomic read-only Btrfs snapshot of
# the filesystem that holds Docker's named volumes and bind-mounts the volume
# directory from that snapshot at a fixed path. It then restarts the idle
# Restic container so its bind picks up the new mount: a container keeps the
# mount it started with, and propagation cannot replace a mount that sits at
# the bind's own path. Restic therefore reads a crash-consistent copy instead
# of files that change during a minutes-long backup.
#
# It never touches live data: it creates, mounts, unmounts and deletes only
# its own snapshots under STATE_ROOT, and restarts only the Restic container.
set -Eeuo pipefail
umask 022

source_fs=${RESTIC_SOURCE_SNAPSHOT_FS:-/srv}
source_subpath=${RESTIC_SOURCE_SNAPSHOT_SUBPATH:-docker-volumes}
state_root=${RESTIC_SOURCE_SNAPSHOT_ROOT:-$source_fs/.restic-source}
container=${RESTIC_SOURCE_SNAPSHOT_CONTAINER:-restic}

case "$source_subpath" in
    ''|/*|*..*) echo "RESTIC_SOURCE_SNAPSHOT_SUBPATH must be a relative path inside the filesystem" >&2; exit 1 ;;
esac
case "$state_root" in
    "$source_fs"/?*) ;;
    *) echo "RESTIC_SOURCE_SNAPSHOT_ROOT must be inside $source_fs" >&2; exit 1 ;;
esac

snapshots=$state_root/snapshots
mount_point=$state_root/appdata
state=$state_root/state
stamp=$state/snapshot.env

exec 9>"${RESTIC_SOURCE_SNAPSHOT_LOCK:-/run/restic-source-snapshot.lock}"
flock -n 9 || { echo "Another source snapshot is running" >&2; exit 1; }

# Refuse a missing or wrong mount instead of snapshotting an empty directory.
[ "$(findmnt -n -o TARGET -T "$source_fs" | tail -1)" = "$source_fs" ] || {
    echo "$source_fs is not a mounted filesystem" >&2; exit 1; }
[ "$(findmnt -n -o FSTYPE -T "$source_fs" | tail -1)" = btrfs ] || {
    echo "$source_fs is not Btrfs" >&2; exit 1; }
btrfs subvolume show "$source_fs" >/dev/null
[ -d "$source_fs/$source_subpath" ] || {
    echo "$source_fs/$source_subpath does not exist" >&2; exit 1; }

mkdir -p "$snapshots" "$mount_point" "$state"
# A failed run must not leave a stamp that vouches for an older snapshot.
rm -f "$stamp"

container_running() {
    [ -n "$container" ] && [ "$(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null)" = true ]
}

# The scheduler's lock covers its own backups. Other operations, such as the
# Mylar archive repair, run restic through `docker exec` without that lock, and
# a restart would kill them, so any restic process also counts as busy.
refuse_busy_container() {
    local commands
    if docker exec "$container" test -e /run/lock/backup.lock; then
        echo "A backup is running in $container; $1" >&2
        exit 1
    fi
    commands=$(docker top "$container" -eo pid,comm)
    # An unreaped zombie holds nothing and would otherwise block every night.
    if awk 'NR > 1 && $2 == "restic" && $3 != "<defunct>" { found = 1 } END { exit !found }' <<<"$commands"; then
        echo "A restic command is running in $container; $1" >&2
        exit 1
    fi
}

# Never swap the source under a running backup.
if container_running; then
    refuse_busy_container "snapshot not replaced"
fi

# Remove a half-finished snapshot from an interrupted run.
if [ -e "$snapshots/next" ]; then
    btrfs -q subvolume delete "$snapshots/next"
fi

sync -f "$source_fs"
btrfs -q subvolume snapshot -r "$source_fs" "$snapshots/next"

# A container started earlier still holds the old snapshot after this; the
# restart below replaces it, and the guard refuses a backup if it did not.
while mountpoint -q "$mount_point"; do
    umount "$mount_point"
done
if [ -e "$snapshots/current" ]; then
    btrfs -q subvolume delete "$snapshots/current"
fi
mv -T "$snapshots/next" "$snapshots/current"

mount --bind "$snapshots/current/$source_subpath" "$mount_point"
mount -o remount,bind,ro "$mount_point"

device=$(stat -c %d "$mount_point")
# A stopped container is left stopped; it binds the new mount when started.
if container_running; then
    # Taking the snapshot takes time; look again right before the restart.
    refuse_busy_container "container not restarted, and the guard will refuse the scheduled backup"
    docker restart "$container" >/dev/null
    seen=$(docker exec "$container" stat -c %d /data/appdata)
    [ "$seen" = "$device" ] || {
        echo "$container does not see the new snapshot at /data/appdata" >&2; exit 1; }
fi
taken=$(date +%s)
printf 'SNAPSHOT_EPOCH=%s\nSNAPSHOT_DEV=%s\n' "$taken" "$device" > "$stamp.tmp"
mv -f "$stamp.tmp" "$stamp"
echo "Source snapshot ready at $mount_point (device $device)"
