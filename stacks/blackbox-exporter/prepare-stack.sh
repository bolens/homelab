#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env

_cfg="$(prepare_stack__expand_home_in_path "${HOME}/.config/blackbox-exporter/blackbox.yml")"
if [[ -f stack.env ]]; then
  _line=$(grep -E "^BLACKBOX_CONFIG_PATH=" stack.env 2>/dev/null | tail -1) || true
  if [[ -n "$_line" ]]; then
    _val="${_line#*=}"; _val="${_val%$'\r$'}"
    _val="${_val#\"}"; _val="${_val%\"}"; _val="${_val#'}"; _val="${_val%'}"
    [[ -n "$_val" ]] && _cfg="$(prepare_stack__expand_home_in_path "$_val")"
  fi
fi
mkdir -p "$(dirname "$_cfg")"
if [[ ! -f "$_cfg" ]]; then
  cp "$_PREPDIR/blackbox.yml.example" "$_cfg"
  prepare_stack_msg "created ${_cfg} from blackbox.yml.example — edit probe targets before starting."
else
  prepare_stack_msg "${_cfg} already exists (left unchanged)."
fi

prepare_stack_copy_caddy
# Compose creates its own outbound probe-egress bridge at deployment time.
prepare_stack_ensure_docker_network "telemetry" "true"
prepare_stack_msg "Optional docker-compose.uptime.yml adds a public-DNS exporter on existing ingress networks for uptime probes; review README first."
prepare_stack_end
