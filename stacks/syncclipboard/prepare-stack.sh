#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
for name in appsettings.json secrets.env; do
  if [[ ! -e "$name" ]]; then
    (umask 077; cp "$name.example" "$name")
    prepare_stack_msg "created $name from its public example; review required."
  fi
done
prepare_stack_msg "Prefer stage-infisical-secrets.py for secrets.env; preparation never retrieves credentials."
prepare_stack_msg "Private TLS is opt-in: copy appsettings.private-tls.json.example and supply tls/server.pem and tls/server-key.pem."
prepare_stack_ensure_docker_network "ingress-sensitive"
prepare_stack_end
