#!/usr/bin/env bash
# Write per-container up/health metrics for Node Exporter's textfile collector.
#
# Usage: container-health.sh LIST_FILE OUTPUT_DIR [MARKER_NAME=PATH ...]
#
# LIST_FILE holds one expected container name per line (# comments allowed).
# A container counts as up when it is running and either healthy or has no
# health check. Missing, stopped, paused, restarting, starting and unhealthy
# containers report 0. Each MARKER_NAME=PATH emits homelab_marker_present,
# 1 while PATH exists. One bounded `docker inspect` gives every container the
# same observation. Output is written to a temporary file and renamed, so
# Node Exporter never reads a partial file. No labels carry secrets.
set -euo pipefail
umask 022

if (( $# < 2 )); then
  printf 'Usage: %s LIST_FILE OUTPUT_DIR [MARKER_NAME=PATH ...]\n' "$0" >&2
  exit 2
fi
list=$1 outdir=$2
shift 2

mapfile -t names < <(sed -e 's/#.*//' -e 's/[[:space:]]//g' -- "$list" | grep -E '^[A-Za-z0-9][A-Za-z0-9_.-]*$' || true)
if (( ${#names[@]} == 0 )); then
  printf 'No container names in %s\n' "$list" >&2
  exit 2
fi

exec 9>"$outdir/.container_health.lock"
flock -n 9 || exit 0

declare -A states=()
# inspect exits nonzero when any name is missing but still prints the others.
snapshot=$(timeout 12 docker inspect --type container \
  --format '{{.Name}} {{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
  "${names[@]}" 2>/dev/null) || true
if [[ -z "$snapshot" ]] && ! timeout 12 docker info >/dev/null 2>&1; then
  # Without a daemon answer, keep the old file so the staleness alert fires.
  printf 'Docker did not answer; leaving previous metrics to age out\n' >&2
  exit 1
fi
while read -r name state health; do
  [[ -n "${name:-}" ]] && states["${name#/}"]="$state $health"
done <<< "$snapshot"

tmp=$(mktemp "$outdir/.container_health.prom.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
{
  printf '# HELP homelab_container_up 1 when the expected container is running and healthy or has no health check.\n'
  printf '# TYPE homelab_container_up gauge\n'
  for name in "${names[@]}"; do
    read -r state health <<< "${states[$name]:-missing unknown}"
    up=0
    if [[ "$state" == running && ( "$health" == healthy || "$health" == none ) ]]; then up=1; fi
    printf 'homelab_container_up{container="%s"} %d\n' "$name" "$up"
  done
  printf '# HELP homelab_container_state_info Docker state and health of each expected container.\n'
  printf '# TYPE homelab_container_state_info gauge\n'
  for name in "${names[@]}"; do
    read -r state health <<< "${states[$name]:-missing unknown}"
    printf 'homelab_container_state_info{container="%s",state="%s",health="%s"} 1\n' "$name" "$state" "$health"
  done
  if (( $# > 0 )); then
    printf '# HELP homelab_marker_present 1 while a named failure marker file exists.\n'
    printf '# TYPE homelab_marker_present gauge\n'
    for marker in "$@"; do
      mname=${marker%%=*} mpath=${marker#*=}
      [[ "$mname" =~ ^[a-z][a-z0-9_]*$ && "$mpath" != "$marker" ]] || { printf 'Bad marker %q\n' "$marker" >&2; exit 2; }
      present=0; [[ -e "$mpath" ]] && present=1
      printf 'homelab_marker_present{marker="%s"} %d\n' "$mname" "$present"
    done
  fi
  printf '# HELP homelab_container_report_timestamp_seconds Unix time of the last completed report.\n'
  printf '# TYPE homelab_container_report_timestamp_seconds gauge\n'
  printf 'homelab_container_report_timestamp_seconds %s\n' "$(date +%s)"
} > "$tmp"
chmod 0644 -- "$tmp"
mv -f -- "$tmp" "$outdir/container_health.prom"
trap - EXIT
