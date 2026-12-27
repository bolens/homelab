#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "backup" true
prepare_stack_msg "For local backups, verify the destination filesystem and create RESTIC_LOCAL_PATH before selecting docker-compose.local-backup.yml; preparation does not create it."
prepare_stack_msg "For docker-compose.source-snapshot.yml, install and run source-snapshot/restic-source-snapshot as root first; preparation does not create snapshots or mounts."
prepare_stack_msg "Create RESTIC_METRICS_DIR (default /var/lib/restic-metrics) and link restic_backup.prom into the Node Exporter textfile directory; preparation does not create host paths."
prepare_stack_end
