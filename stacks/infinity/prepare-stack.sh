#!/usr/bin/env bash
set -euo pipefail

_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"

prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_ensure_docker_network "ai-backend" "true"
prepare_stack_msg "Stage the pinned model with docker compose run --rm download-model before starting Infinity."
prepare_stack_end
