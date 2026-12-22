#!/bin/sh
# Called by PRE_COMMANDS in docker-compose.source-snapshot.yml. Refuse a
# scheduled backup unless /data/appdata is the fresh read-only snapshot that
# restic-source-snapshot recorded, so a missed timer or a missing mount can
# never produce a backup of an empty directory or of stale data.
set -eu

stamp=/etc/restic/source-snapshot/snapshot.env
max_age=${RESTIC_SOURCE_SNAPSHOT_MAX_AGE:-21600}

fail() {
    echo "Source snapshot guard: $1" >&2
    exit 1
}

[ -r "$stamp" ] || fail "no snapshot stamp; run restic-source-snapshot on the host"
epoch=$(sed -n 's/^SNAPSHOT_EPOCH=\([0-9][0-9]*\)$/\1/p' "$stamp")
device=$(sed -n 's/^SNAPSHOT_DEV=\([0-9][0-9]*\)$/\1/p' "$stamp")
[ -n "$epoch" ] && [ -n "$device" ] || fail "malformed snapshot stamp"

age=$(( $(date +%s) - epoch ))
[ "$age" -ge 0 ] && [ "$age" -le "$max_age" ] || fail "snapshot is ${age}s old"
[ "$(stat -c %d /data/appdata)" = "$device" ] || fail "/data/appdata is not the recorded snapshot"
[ -n "$(ls -A /data/appdata)" ] || fail "/data/appdata is empty"
echo "Source snapshot guard: reading snapshot taken ${age}s ago"
