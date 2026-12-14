#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
umask 077
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-sensitive"
prepare_stack_msg "Copy the complete skills directory with this stack. Optional task notifications require docker-compose.notifications.yml, a private observer config and an existing owner-writable state directory."
prepare_stack_msg "Optional interception controls are documented in interception/README.md. Preparation never imports policies or starts assessment tasks."
prepare_stack_msg "Optional custom tools require docker-compose.tools.yml, the complete tools directory, a private Infisical-derived config and an existing owner-writable state directory. Preparation does not register tools."
prepare_stack_end
