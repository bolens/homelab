#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-admin"
prepare_stack_ensure_docker_network "telemetry" "true"
prepare_stack_msg "optional: install-authentik-plugin.sh stages a checksum-pinned plugin; it never starts Gotify. See README before enabling the plugins override."
prepare_stack_msg "optional: docker-compose.events.yml adds the shared event adapter used by the forge and Audiobookshelf overlays; initialize its state volume and private tokens explicitly as described in README."
prepare_stack_msg "optional: docker-compose.forge.yml accepts signed Gitea events on a chosen private VPN IPv4 address (docker-compose.forge-fallback.yml adds a second one); review the callback policy in README before deployment."
prepare_stack_msg "optional: docker-compose.audiobookshelf.yml adds restricted Audiobookshelf failure delivery on that existing private callback; configure its separate tokens explicitly."
prepare_stack_end
