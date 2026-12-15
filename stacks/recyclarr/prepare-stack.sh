#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
mkdir -p config
if [[ ! -e config/recyclarr.yml && ! -L config/recyclarr.yml ]]; then
  (set -o noclobber; cat recyclarr.yml.example > config/recyclarr.yml)
  prepare_stack_msg "created config/recyclarr.yml from recyclarr.yml.example — review before deployment."
fi
prepare_stack_ensure_docker_network "media-automation"
prepare_stack_end
