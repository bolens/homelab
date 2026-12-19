#!/bin/bash
# Host-side helper for docker-compose.source-snapshot.yml. Run as root shortly
# before the Restic schedule. It takes one atomic read-only Btrfs snapshot of
# the filesystem that holds Docker's named volumes and bind-mounts the volume
# directory from that snapshot at a fixed path. The Restic container sees each
# new mount through rslave propagation, so it reads a crash-consistent copy
# instead of files that change during a minutes-long backup.
#
# It never touches live data: it creates, mounts, unmounts and deletes only
# its own snapshots under STATE_ROOT. Containers are not stopped or started.
set -Eeuo pipefail
umask 022

source_fs=${RESTIC_SOURCE_SNAPSHOT_FS:-/srv}
source_subpath=${RESTIC_SOURCE_SNAPSHOT_SUBPATH:-docker-volumes}
state_root=${RESTIC_SOURCE_SNAPSHOT_ROOT:-$source_fs/.restic-source}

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

exec 9>/run/restic-source-snapshot.lock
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

# Remove a half-finished snapshot from an interrupted run.
if [ -e "$snapshots/next" ]; then
    btrfs -q subvolume delete "$snapshots/next"
fi

sync -f "$source_fs"
btrfs -q subvolume snapshot -r "$source_fs" "$snapshots/next"

# Unmounting also unmounts the container's propagated copy. A reader that
# still holds the old snapshot makes the deletion below fail, and the missing
# stamp then fails the next backup instead of letting it read stale data.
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
taken=$(date +%s)
printf 'SNAPSHOT_EPOCH=%s\nSNAPSHOT_DEV=%s\n' "$taken" "$device" > "$stamp.tmp"
mv -f "$stamp.tmp" "$stamp"
echo "Source snapshot ready at $mount_point (device $device)"
