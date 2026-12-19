#!/usr/bin/env bash
set -euo pipefail
umask 077

if (( $# < 2 || $# > 3 )); then
    printf 'Usage: %s STATE_DIR METRICS_DIR [COMPOSE_BINARY]\n' "$0" >&2
    exit 2
fi

state_dir="$(realpath -e -- "$1")"
metrics_dir="$(realpath -e -- "$2")"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

compose=(docker compose)
if (( $# == 3 )); then
    compose=("$3")
fi

exec 9>"$state_dir/preview.lock"
if ! flock -n 9; then
    exit 0
fi

log="$state_dir/preview.log"
printf 'Recyclarr preview started at %s\n' "$(date -Is)" > "$log"
ok=1
message='Recyclarr preview completed'
result=0
if timeout -k 30s 15m "${compose[@]}" --env-file stack.env --env-file .env.infisical/stack.env \
    run --rm --pull never --no-deps -T recyclarr sync --preview >> "$log" 2>&1; then
    :
else
    result=$?
    ok=0
    message="Recyclarr preview failed (exit $result)"
fi
printf '%s: %s\n' "$(date -Is)" "$message" >> "$log"

# Textfile heartbeat for Prometheus. The last success time survives failures.
prom="$metrics_dir/recyclarr_preview.prom"
now=$(date +%s)
last=$(sed -n 's/^recyclarr_preview_last_success_timestamp_seconds \([0-9][0-9]*\)$/\1/p' "$prom" 2>/dev/null || true)
(( ok )) && last=$now
tmp=$(mktemp "$metrics_dir/.recyclarr_preview.prom.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
{
    printf '# TYPE recyclarr_preview_last_status gauge\nrecyclarr_preview_last_status %d\n' "$ok"
    printf '# TYPE recyclarr_preview_last_run_timestamp_seconds gauge\nrecyclarr_preview_last_run_timestamp_seconds %s\n' "$now"
    if [[ -n "$last" ]]; then
        printf '# TYPE recyclarr_preview_last_success_timestamp_seconds gauge\nrecyclarr_preview_last_success_timestamp_seconds %s\n' "$last"
    fi
} > "$tmp"
chmod 0644 -- "$tmp"
if ! mv -f -- "$tmp" "$prom"; then
    printf '%s: heartbeat was not written\n' "$(date -Is)" >> "$log"
    logger -t recyclarr-preview -- 'Recyclarr heartbeat was not written'
    exit 1
fi
trap - EXIT

exit "$result"
