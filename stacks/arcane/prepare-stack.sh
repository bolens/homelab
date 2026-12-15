#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-admin"
prepare_stack_msg "Stage secrets separately. Replace the bootstrap admin password before publishing ingress."
prepare_stack_msg "Remote agent: use docker-compose.agent.yml alone with an explicit private env cache."
prepare_stack_end
