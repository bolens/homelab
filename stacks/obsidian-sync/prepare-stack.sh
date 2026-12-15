#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
if [[ ! -e tailnet_caddy_snippet.conf && ! -L tailnet_caddy_snippet.conf ]]; then
  cp tailnet_caddy_snippet.conf.example tailnet_caddy_snippet.conf
  prepare_stack_msg "created tailnet_caddy_snippet.conf for the optional private HTTPS route."
fi
if [[ ! -e vpn_listeners.caddy && ! -L vpn_listeners.caddy ]]; then
  cp vpn_listeners.caddy.example vpn_listeners.caddy
  prepare_stack_msg "created vpn_listeners.caddy for the optional VPN listeners."
fi
prepare_stack_msg "Verify the existing vault mount, stage the Infisical credential hash, and review the tunnel network before deployment."
prepare_stack_end
