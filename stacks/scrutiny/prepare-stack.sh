#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-admin"
prepare_stack_ensure_docker_network "mail-clients" "true"
prepare_stack_msg "optional: scrutiny-notifications.yaml.example and gotify-curl.conf.example are not copied automatically; install gotify-notify.sh and private credentials explicitly as described in README."
prepare_stack_msg "optional: collector-usb.yaml.example is not copied automatically; verify the disk identity and supported SMART commands before merging its per-device profile."
prepare_stack_end
