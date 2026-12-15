#!/usr/bin/env bash
set -euo pipefail
umask 077

if (( $# < 1 || $# > 2 )); then
    printf 'Usage: %s PUSH_CURL_CONFIG [COMPOSE_BINARY]\n' "$0" >&2
    exit 2
fi

push_config="$(realpath -e -- "$1")"
state_dir="$(dirname -- "$push_config")"
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

compose=(docker compose)
if (( $# == 2 )); then
    compose=("$2")
fi

exec 9>"$state_dir/preview.lock"
if ! flock -n 9; then
    exit 0
fi

log="$state_dir/preview.log"
printf 'Recyclarr preview started at %s\n' "$(date -Is)" > "$log"
status=up
message='Recyclarr preview completed'
result=0
if timeout -k 30s 15m "${compose[@]}" --env-file stack.env --env-file .env.infisical/stack.env \
    run --rm --pull never --no-deps -T recyclarr sync --preview >> "$log" 2>&1; then
    :
else
    result=$?
    status=down
    message="Recyclarr preview failed (exit $result)"
fi
printf '%s: %s\n' "$(date -Is)" "$message" >> "$log"

if ! response="$(curl -q --config "$push_config" --fail --silent --retry 2 --retry-max-time 25 \
    --connect-timeout 5 --max-time 10 --get --data-urlencode "status=$status" \
    --data-urlencode "msg=$message" 2>/dev/null)" ||
    ! [[ "$response" =~ \"ok\"[[:space:]]*:[[:space:]]*true ]]; then
    printf '%s: Uptime Kuma did not accept the heartbeat\n' "$(date -Is)" >> "$log"
    logger -t recyclarr-preview -- 'Uptime Kuma did not accept the Recyclarr heartbeat'
    exit 1
fi

exit "$result"
