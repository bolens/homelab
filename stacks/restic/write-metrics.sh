#!/bin/sh
# Record a Restic run for Node Exporter's textfile collector.
# Usage: write-metrics.sh success|failure [METRICS_DIR]
# The last success time survives failed runs, so Prometheus can alert both on
# a failed run and on a missing successful run. Writes are atomic renames.
set -eu
status=${1:-}
dir=${2:-/metrics}
case $status in
  success) ok=1 ;;
  failure) ok=0 ;;
  *) echo "usage: write-metrics.sh success|failure [METRICS_DIR]" >&2; exit 2 ;;
esac
if [ ! -d "$dir" ]; then
  echo "restic metrics: $dir is missing; run not recorded" >&2
  exit 1
fi
file=$dir/restic_backup.prom
now=$(date +%s)
last=$(sed -n 's/^restic_backup_last_success_timestamp_seconds \([0-9][0-9]*\)$/\1/p' "$file" 2>/dev/null || true)
[ "$ok" = 1 ] && last=$now
tmp=$(mktemp "$dir/.restic_backup.prom.XXXXXX")
trap 'rm -f "$tmp"' EXIT
{
  echo '# HELP restic_backup_last_status 1 when the last run completed backup and retention.'
  echo '# TYPE restic_backup_last_status gauge'
  echo "restic_backup_last_status $ok"
  echo '# HELP restic_backup_last_run_timestamp_seconds Unix time of the last finished run.'
  echo '# TYPE restic_backup_last_run_timestamp_seconds gauge'
  echo "restic_backup_last_run_timestamp_seconds $now"
  if [ -n "$last" ]; then
    echo '# HELP restic_backup_last_success_timestamp_seconds Unix time of the last successful run.'
    echo '# TYPE restic_backup_last_success_timestamp_seconds gauge'
    echo "restic_backup_last_success_timestamp_seconds $last"
  fi
} > "$tmp"
chmod 0644 "$tmp"
mv -f "$tmp" "$file"
trap - EXIT
