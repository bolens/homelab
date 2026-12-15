#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
if [[ ! -f stack.env.secrets ]]; then
    (umask 077; cp stack.env.secrets.example stack.env.secrets)
    prepare_stack_msg "created private secret template; stage actual values from Infisical before deployment."
fi
prepare_stack_ensure_docker_network "ingress-public"
prepare_stack_msg "initialize the data volume ownership for UID/GID 1000 before the first deployment; see README."
prepare_stack_msg "configure owner-restricted identity and whole-site edge policies before enabling ingress."
prepare_stack_end
