#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
mkdir -p config
if [[ ! -e config/config.yml && ! -L config/config.yml ]]; then
  (set -o noclobber; cat config.yml.example > config/config.yml)
  prepare_stack_msg "created config/config.yml from config.yml.example — review before deployment."
fi
prepare_stack_ensure_docker_network "ingress-sensitive"
prepare_stack_end
