#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_ensure_dir_from_env NAVIDRUMS_DOWNLOADS_PATH /srv/media/downloads/navidrums require-existing
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-public"
prepare_stack_msg "Configure owner-only Access and connector JWT validation before exposing this interface. Review provider configuration separately."
prepare_stack_end
