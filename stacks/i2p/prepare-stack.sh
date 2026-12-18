#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_dir_from_env "I2P_DATA" "/srv/i2p" require-existing
prepare_stack_ensure_dir_from_env "I2P_SNARK_DATA" "/srv/i2psnark" require-existing
prepare_stack_ensure_docker_network "p2p-services"
prepare_stack_msg "Review listener bindings, escrow identity keys in Infisical, and verify a Restic restore before migration."
prepare_stack_end
