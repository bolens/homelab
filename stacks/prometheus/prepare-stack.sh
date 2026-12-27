#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env

_cfg="$(prepare_stack__expand_home_in_path "${HOME}/.config/prometheus/prometheus.yml")"
if [[ -f stack.env ]]; then
  _line=$(grep -E "^PROMETHEUS_CONFIG_PATH=" stack.env 2>/dev/null | tail -1) || true
  if [[ -n "$_line" ]]; then
    _val="${_line#*=}"; _val="${_val%$'\r$'}"
    _val="${_val#\"}"; _val="${_val%\"}"; _val="${_val#'}"; _val="${_val%'}"
    [[ -n "$_val" ]] && _cfg="$(prepare_stack__expand_home_in_path "$_val")"
  fi
fi
mkdir -p "$(dirname "$_cfg")"
if [[ ! -f "$_cfg" ]]; then
  cp "$_PREPDIR/prometheus.yml.example" "$_cfg"
  prepare_stack_msg "created ${_cfg} from prometheus.yml.example — review scrape configs."
else
  prepare_stack_msg "${_cfg} already exists (left unchanged)."
fi

_cfg="$(prepare_stack__expand_home_in_path "${HOME}/.config/prometheus/rules")"
if [[ -f stack.env ]]; then
  _line=$(grep -E "^PROMETHEUS_RULES_DIR=" stack.env 2>/dev/null | tail -1) || true
  if [[ -n "$_line" ]]; then
    _val="${_line#*=}"; _val="${_val%$'\r$'}"
    _val="${_val#\"}"; _val="${_val%\"}"; _val="${_val#'}"; _val="${_val%'}"
    [[ -n "$_val" ]] && _cfg="$(prepare_stack__expand_home_in_path "$_val")"
  fi
fi
mkdir -p "$_cfg"
if [[ ! -f "$_cfg/alerts.yml" ]]; then
  cp "$_PREPDIR/alerts.yml.example" "$_cfg/alerts.yml"
  prepare_stack_msg "created ${_cfg}/alerts.yml from alerts.yml.example."
else
  prepare_stack_msg "${_cfg}/alerts.yml already exists (left unchanged)."
fi

for _uptime in uptime-http-targets.yml uptime-tcp-targets.yml uptime-alerts.yml; do
  if [[ ! -f "$_cfg/$_uptime" ]]; then
    cp "$_PREPDIR/uptime/$_uptime.example" "$_cfg/$_uptime"
    prepare_stack_msg "created ${_cfg}/${_uptime}; see uptime/README.md before adding its jobs and rule file."
  else
    prepare_stack_msg "${_cfg}/${_uptime} already exists (left unchanged)."
  fi
done

prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "telemetry" "true"
prepare_stack_msg "Producer-owned Infisical credential staging is explicit; see README."
prepare_stack_msg "Optional LiteLLM scrape: merge litellm-scrape.yml.example after staging its credential."
prepare_stack_end
