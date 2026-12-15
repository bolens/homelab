#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
if [[ ! -f ruleset.yaml ]]; then
    cp ruleset.yaml.example ruleset.yaml
    prepare_stack_msg "created ruleset.yaml; review publisher rules before use."
fi
prepare_stack_ensure_docker_network "ingress-sensitive"
prepare_stack_msg "uses the shared FlareSolverr on ingress-sensitive; deploy that stack separately."
prepare_stack_msg "configure an Authentik single-application proxy provider and attach it to the embedded outpost before enabling ingress."
prepare_stack_end
