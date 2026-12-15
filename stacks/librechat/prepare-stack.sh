#!/usr/bin/env bash
set -euo pipefail

_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"

prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ai-backend" "true"
prepare_stack_ensure_docker_network "ingress-public"
prepare_stack_msg "optional ChatGPT OAuth uses a separate restricted LiteLLM service key; existing providers and stored configuration remain operator-owned."
prepare_stack_msg "supply stable CREDS_KEY and CREDS_IV through the deployment's secret delivery; preserve existing values with application backups."
prepare_stack_end
