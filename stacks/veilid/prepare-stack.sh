#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "p2p-services"
prepare_stack_ensure_docker_volume "veilid-data"
prepare_stack_msg "Build the reviewed pinned image; escrow generated identities before publishing owner-protected ingress."
prepare_stack_msg "The image initializes missing native configuration from veilid-server.conf.example; edit the persistent copy to customize it."
prepare_stack_end
