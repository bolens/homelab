#!/usr/bin/env bash
# Prepare local files before first deploy. Safe to re-run: existing files are not overwritten.
set -euo pipefail
umask 077

_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"

prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env

_copy_example() {
  local example="$1" target="$2" hint="$3"
  if [[ ! -f "$target" ]] && [[ -f "$example" ]]; then
    cp "$example" "$target"
    prepare_stack_msg "created $target from $example — $hint"
  else
    prepare_stack_msg "$target already exists or no example (skipped)."
  fi
}

mkdir -p config/traefik config/letsencrypt config/traefik/logs
_copy_example config/config.example.yml config/config.yml \
  "set dashboard_url, base_domain, gerbil.base_endpoint and server.secret (generate: openssl rand -hex 32)."
_copy_example config/traefik/traefik_config.example.yml config/traefik/traefik_config.yml \
  "set the ACME email."
_copy_example config/traefik/dynamic_config.example.yml config/traefik/dynamic_config.yml \
  "set the dashboard hostname and any TLS passthrough hostnames."

prepare_stack_end
