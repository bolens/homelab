#!/usr/bin/env bash
# Root-side steps for upgrading the Woodpecker server stack. See ../README.md.
#
#   host.sh status
#   host.sh check              read-only preflight: config drift beyond images
#   host.sh images  WORKDIR    build and verify the patched images from `prepare`
#   host.sh backup  WORKDIR    Restic recovery point + disposable-restore verification
#   host.sh upgrade WORKDIR    pause agents, drain, switch images (agents stay paused)
#   host.sh unpause WORKDIR    restore the recorded agent scheduling state
#
# Compose files, env files and containers are discovered from the running
# stack's labels, so the deployment's own override and secret caches are reused.
# Environment: WP_PROJECT (woodpecker-ci), WP_RESTIC_CONTAINER (restic),
# WP_DRAIN_MINUTES (60), WP_STALE_HOURS (6), WP_ACCEPT_DRIFT (services whose
# reviewed config drift may be applied, comma separated).
set -euo pipefail

PROJECT=${WP_PROJECT:-woodpecker-ci}
RESTIC=${WP_RESTIC_CONTAINER:-restic}
DRAIN_MINUTES=${WP_DRAIN_MINUTES:-60}
STALE_HOURS=${WP_STALE_HOURS:-6}
ACCEPT_DRIFT=${WP_ACCEPT_DRIFT:-}
HELPER="$(cd -- "$(dirname -- "$0")" && pwd)/woodpecker_upgrade.py"
COUNTS="select (select count(*) from repos),(select count(*) from pipelines),(select coalesce(max(id),0) from pipelines),(select count(*) from users),(select count(*) from secrets),(select count(*) from migration),(select count(*) from steps),(select count(*) from orgs)"

log() { printf '[%s] %s\n' "$(date +%T)" "$*"; }
die() { log "ERROR: $*" >&2; exit 1; }

container() { # service -> container id (running or stopped)
  docker ps -aq --filter "label=com.docker.compose.project=$PROJECT" \
    --filter "label=com.docker.compose.service=$1" | head -1
}
label() { docker inspect "$1" --format "{{index .Config.Labels \"$2\"}}"; }

SERVER=$(container server); PG=$(container postgres)
[ -n "$SERVER" ] && [ -n "$PG" ] || die "stack $PROJECT not found"
DIR=$(label "$SERVER" com.docker.compose.project.working_dir)
COMPOSE=(docker compose --project-directory "$DIR")
IFS=, read -r -a _files <<<"$(label "$SERVER" com.docker.compose.project.config_files)"
for f in "${_files[@]}"; do COMPOSE+=(-f "$f"); done
ENV_FILES=(); _env_label=$(label "$SERVER" com.docker.compose.project.environment_file)
if [ -n "$_env_label" ]; then IFS=, read -r -a ENV_FILES <<<"$_env_label"; fi
for e in "${ENV_FILES[@]}"; do COMPOSE+=(--env-file "$e"); done
OVERRIDE=""
for f in "${_files[@]}"; do case $f in *override*) OVERRIDE=$f ;; esac; done

psqlc() { docker exec "$PG" sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -Atc "$1"' sh "$1"; }
health() { docker inspect "$1" --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}'; }
wait_healthy() { for _ in $(seq 1 60); do [ "$(health "$1")" = healthy ] && return 0; sleep 5; done; return 1; }
receipt() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$WORK/receipt.json" "$1"; }
need_work() {
  [ -n "${1:-}" ] || die "WORKDIR required"
  WORK=$(cd -- "$1" && pwd); [ -s "$WORK/receipt.json" ] || die "$WORK/receipt.json missing; run prepare first"
  STATE="$WORK/host"; install -d -m 700 "$STATE"
}

cmd_status() {
  log "compose: ${COMPOSE[*]:3}"
  docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Names}}\t{{.Image}}\t{{.Status}}'
  psqlc "select name||' '||version||' no_schedule='||no_schedule||' seen '||(now()-to_timestamp(last_contact))::text from agents order by id"
  psqlc "select 'running workflows: '||count(*) from workflows where state='running'"
  log "counts (repos|pipelines|max id|users|secrets|migrations|steps|orgs): $(psqlc "$COUNTS")"
}

cmd_images() {
  need_work "$1"
  for kind in server agent; do
    local tag; tag=$(receipt "${kind}_image")
    docker build -q -t "$tag" "$WORK/$kind-ctx" >/dev/null
    local id; id=$(docker create "$tag")
    local got; got=$(docker cp "$id:/bin/woodpecker-$kind" - | tar -xO | sha256sum | cut -c1-64)
    docker rm "$id" >/dev/null
    [ "$got" = "$(receipt "${kind}_binary_sha256")" ] || die "$tag binary hash mismatch"
    log "$tag ok: $(docker run --rm --network none --entrypoint "/bin/woodpecker-$kind" "$tag" --version)"
  done
}

restic_path() { # host path -> path inside the restic container
  local host=$1
  docker inspect "$RESTIC" --format '{{range .Mounts}}{{.Source}}={{.Destination}}{{"\n"}}{{end}}' |
    while IFS='=' read -r src dst; do
      [ -n "$src" ] || continue
      case $host/ in "$src"/*) printf '%s%s\n' "$dst" "${host#"$src"}"; break ;; esac
    done
}

cmd_backup() {
  need_work "$1"
  local tag; tag="$PROJECT-upgrade-$(receipt version)-$(date +%Y%m%d%H%M)"
  local rhost; rhost=$(docker exec "$RESTIC" hostname)
  docker exec "$RESTIC" sh -c 'pgrep -x restic >/dev/null' && die "a restic job is already running"
  [ "$(docker exec "$RESTIC" restic --no-lock list locks 2>/dev/null | wc -l)" = 0 ] || die "repository is locked"

  local sources=()
  local stack_src; stack_src=$(restic_path "$DIR"); [ -n "$stack_src" ] || die "stack directory not visible to $RESTIC"
  sources+=("$stack_src")
  local pg_vols; pg_vols=$(docker inspect "$PG" --format '{{range .Mounts}}{{.Name}} {{end}}')
  for vol in $(docker volume ls -q --filter "label=com.docker.compose.project=$PROJECT"); do
    case " $pg_vols " in *" $vol "*) continue ;; esac  # live DB files are covered by the dump
    local p; p=$(restic_path "$(docker volume inspect "$vol" --format '{{.Mountpoint}}')")
    if [ -n "$p" ]; then sources+=("$p"); else log "warning: volume $vol is not visible to $RESTIC"; fi
  done

  local before after dump="$STATE/woodpecker-postgres.dump"
  before=$(psqlc "$COUNTS")
  docker exec "$PG" sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"$dump"
  after=$(psqlc "$COUNTS")
  local dump_sha; dump_sha=$(sha256sum "$dump" | cut -c1-64)
  log "dump $(stat -c %s "$dump") bytes; counts $before"

  snap() { sed -nE 's/.*"message_type":"summary".*"snapshot_id":"([0-9a-f]+)".*/\1/p'; }
  local snap_db snap_files
  snap_db=$(docker exec -i "$RESTIC" restic backup --json --host "$rhost" --tag "$tag" --tag woodpecker-db \
    --stdin --stdin-filename "/$PROJECT/woodpecker-postgres.dump" <"$dump" | snap)
  snap_files=$(docker exec "$RESTIC" restic backup --json --host "$rhost" --tag "$tag" --tag woodpecker-files \
    "${sources[@]}" | snap)
  [ -n "$snap_db" ] && [ -n "$snap_files" ] || die "restic did not report snapshot ids"
  log "snapshots db=${snap_db:0:8} files=${snap_files:0:8} tag=$tag"

  [ "$(docker exec "$RESTIC" restic --no-lock dump "$snap_db" "/$PROJECT/woodpecker-postgres.dump" | sha256sum | cut -c1-64)" = "$dump_sha" ] \
    || die "restored dump hash mismatch"
  docker exec "$RESTIC" sh -c 'rm -rf /tmp/wp-verify && mkdir -m 700 /tmp/wp-verify'
  docker exec "$RESTIC" restic --no-lock restore "$snap_files" --target /tmp/wp-verify >/dev/null
  # shellcheck disable=SC2016
  docker exec "$RESTIC" sh -c 'set -e; for p in "$@"; do
      a=$(cd "$p" && find . -type f -exec sha256sum {} + | sort | sha256sum)
      b=$(cd "/tmp/wp-verify$p" && find . -type f -exec sha256sum {} + | sort | sha256sum)
      am=$(cd "$p" && find . -exec stat -c "%a %u %g %n" {} + | sort | sha256sum)
      bm=$(cd "/tmp/wp-verify$p" && find . -exec stat -c "%a %u %g %n" {} + | sort | sha256sum)
      [ "$a" = "$b" ] && [ "$am" = "$bm" ] || { echo "MISMATCH $p"; exit 1; }
      echo "verified $p"; done; rm -rf /tmp/wp-verify' sh "${sources[@]}"

  local check="$PROJECT-restore-check" pg_image; pg_image=$(docker inspect "$PG" --format '{{.Config.Image}}')
  docker rm -f -v "$check" >/dev/null 2>&1 || true
  docker run -d --name "$check" --network none -e POSTGRES_PASSWORD="$(head -c 24 /dev/urandom | base64 | tr -dc A-Za-z0-9)" "$pg_image" >/dev/null
  trap 'docker rm -f -v '"$check"' >/dev/null 2>&1 || true' EXIT
  for _ in $(seq 1 90); do  # the image's temporary init server is not PID 1
    docker exec "$check" sh -c 'tr "\0" " " </proc/1/cmdline | grep -q "^postgres" && pg_isready -U postgres -q' 2>/dev/null && break
    sleep 2
  done
  docker exec "$check" createdb -U postgres woodpecker
  docker exec "$RESTIC" restic --no-lock dump "$snap_db" "/$PROJECT/woodpecker-postgres.dump" |
    docker exec -i "$check" pg_restore -U postgres -d woodpecker --no-owner --no-privileges --exit-on-error
  local restored; restored=$(docker exec "$check" psql -U postgres -d woodpecker -Atc "$COUNTS")
  [ "$restored" = "$before" ] || [ "$restored" = "$after" ] || die "restored counts $restored differ from live $before"
  log "disposable restore on $pg_image matches live counts"
  docker rm -f -v "$check" >/dev/null; trap - EXIT

  rm -f "$dump"
  cat >"$STATE/backup.json" <<EOF
{"tag":"$tag","snapshot_db":"$snap_db","snapshot_files":"$snap_files","dump_sha256":"$dump_sha",
 "sources":"${sources[*]}","counts":"$before","restore_image":"$pg_image","completed":"$(date -Is)"}
EOF
  chmod 600 "$STATE/backup.json"
  log "recovery point recorded in $STATE/backup.json"
}

cmd_pause() {
  [ -s "$STATE/agents.before" ] || psqlc "select string_agg(id||':'||no_schedule, ',' order by id) from agents" >"$STATE/agents.before"
  psqlc "update agents set no_schedule=true" >/dev/null
  log "scheduling paused (previous: $(cat "$STATE/agents.before"))"
}

cmd_unpause() {
  need_work "$1"
  [ -s "$STATE/agents.before" ] || die "no recorded scheduling state"
  local kv
  for kv in $(tr , ' ' <"$STATE/agents.before"); do
    psqlc "update agents set no_schedule=$([ "${kv#*:}" = t ] && echo true || echo false) where id=${kv%%:*}" >/dev/null
  done
  rm -f "$STATE/agents.before"
  log "scheduling restored"
  psqlc "select name||' '||version||' no_schedule='||no_schedule from agents order by id"
}

drain() {
  # Workflows still "running" long past the maximum pipeline timeout are stale records.
  local stale_cut="extract(epoch from now() - interval '$STALE_HOURS hours')" r=1
  psqlc "select 'ignoring stale running workflow '||id||' (started '||to_timestamp(started)||')' from workflows where state='running' and started < $stale_cut" || true
  for i in $(seq 1 $((DRAIN_MINUTES * 4))); do
    r=$(psqlc "select count(*) from workflows where state='running' and started >= $stale_cut")
    [ "$r" = 0 ] && break
    [ $((i % 8)) = 1 ] && log "running workflows: $r"
    sleep 15
  done
  [ "$r" = 0 ] || die "$r workflows still running after $DRAIN_MINUTES minutes"
  log "drained; queued pipelines wait: $(psqlc "select count(*) from pipelines where status='pending'")"
}

drift_check() {
  # A running service must match the files, or differ only by its image.
  local tmp drift="" svc c want got
  tmp=$(mktemp -d)
  hash_of() { # files... -- service
    local args=(docker compose --project-directory "$DIR") f
    while [ "$1" != -- ]; do args+=(-f "$1"); shift; done; shift
    for f in "${ENV_FILES[@]}"; do args+=(--env-file "$f"); done
    "${args[@]}" config --hash "$1" | awk '{print $2}'
  }
  for svc in $("${COMPOSE[@]}" config --services); do
    c=$(container "$svc"); [ -n "$c" ] || continue
    want=$(label "$c" com.docker.compose.config-hash)
    got=$(hash_of "${_files[@]}" -- "$svc")
    if [ "$want" = "$got" ]; then log "config ok: $svc"; continue; fi
    local copies=() f copy
    for f in "${_files[@]}"; do
      copy="$tmp/$svc-$(basename "$f")"; cp -p "$f" "$copy"; copies+=("$copy")
      python3 "$HELPER" set-image "$copy" "$svc" "$(docker inspect "$c" --format '{{.Config.Image}}')" >/dev/null 2>&1 || true
    done
    if [ "$want" = "$(hash_of "${copies[@]}" -- "$svc")" ]; then log "image change only: $svc"
    elif [[ ",$ACCEPT_DRIFT," == *",$svc,"* ]]; then log "config drift accepted: $svc"
    else log "config drift: $svc"; drift=1; fi
  done
  rm -rf "$tmp"
  [ -z "$drift" ] || die "files differ from the running stack beyond images; review, then set WP_ACCEPT_DRIFT"
}

cmd_upgrade() {
  need_work "$1"
  [ -s "$STATE/backup.json" ] || die "run backup first"
  [ -n "$OVERRIDE" ] || die "no override file in ${_files[*]}"
  drift_check
  local server_img agent_img; server_img=$(receipt server_image); agent_img=$(receipt agent_image)
  docker image inspect "$server_img" "$agent_img" >/dev/null || die "run images first"
  local before; before=$(psqlc "$COUNTS")
  install -m 600 "$OVERRIDE" "$STATE/override.before"
  restore() {
    local rc=$?
    if [ -z "${DONE:-}" ]; then
      install -m 600 "$STATE/override.before" "$OVERRIDE"; log "override restored"
      cmd_unpause "$WORK" || true
    fi
    exit "$rc"
  }
  trap restore EXIT
  cmd_pause
  drain
  python3 "$HELPER" set-image "$OVERRIDE" server "$server_img"
  local agent; agent=$(container agent)
  [ -n "$agent" ] && python3 "$HELPER" set-image "$OVERRIDE" agent "$agent_img"
  "${COMPOSE[@]}" config --quiet

  "${COMPOSE[@]}" up -d --no-deps postgres
  wait_healthy "$(container postgres)" || die "postgres unhealthy"
  PG=$(container postgres)
  log "$(psqlc 'select version()' | cut -c1-30); counts $(psqlc "$COUNTS")"
  "${COMPOSE[@]}" up -d --no-deps server
  wait_healthy "$(container server)" || die "server unhealthy"
  docker logs --since 5m "$(container server)" 2>&1 | grep -i -E '"level":"(warn|error|fatal)"' | tail -5 || true
  if [ -n "$agent" ]; then
    if [ "$(docker inspect "$agent" --format '{{.State.Running}}')" = true ]; then
      "${COMPOSE[@]}" up -d --no-deps agent
    else
      "${COMPOSE[@]}" up --no-start --no-deps agent  # keep a deliberately stopped agent stopped
    fi
  fi
  sleep 30
  local after; after=$(psqlc "$COUNTS")
  log "counts before=$before after=$after"
  psqlc "select name||' '||version||' seen '||(now()-to_timestamp(last_contact))::text from agents order by id"
  DONE=1
  log "server stack upgraded; agents remain paused. Update runners, then: host.sh unpause $WORK"
}

case ${1:-} in
  status) cmd_status ;;
  check) drift_check; log "preflight ok" ;;
  images) cmd_images "${2:-}" ;;
  backup) cmd_backup "${2:-}" ;;
  upgrade) cmd_upgrade "${2:-}" ;;
  unpause) cmd_unpause "${2:-}" ;;
  *) sed -n '2,16p' "$0"; exit 2 ;;
esac
