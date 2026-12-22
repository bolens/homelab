#!/usr/bin/env bash
# Prepare local files before first deploy. Safe to re-run: existing stack.env,
# copyparty.conf and caddy_snippet.conf are not overwritten. Starts no containers.
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_sync_dotenv_from_stack_env
prepare_stack_copy_caddy
if [[ ! -e copyparty.conf && ! -L copyparty.conf ]]; then
  (set -o noclobber; cat copyparty.conf.example > copyparty.conf)
  prepare_stack_msg "created copyparty.conf from copyparty.conf.example — review before deployment."
fi
prepare_stack_ensure_dir_from_env "COPYPARTY_DATA_PATH" "/path/to/files" "require-existing"
prepare_stack_ensure_docker_network "ingress-public"
prepare_stack_end
