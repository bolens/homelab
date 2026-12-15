#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "dns-services"
prepare_stack_ensure_docker_network "ingress-admin"
prepare_stack_msg "Optional Infisical authentication staging is manual and preserves native users YAML; see README."
prepare_stack_end
