#!/usr/bin/env bash
set -euo pipefail
umask 077
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_docker_network "ingress-sensitive"
prepare_stack_ensure_docker_network "mail-clients" "true"
prepare_stack_msg "Optional pilot-credentials.json.example is a shape reference; store credentials privately outside Git."
prepare_stack_msg "Optional docker-compose.smtp-ca.yml requires verified relay TLS inputs; preparation does not enable it."
prepare_stack_msg "Private SSO image builds and publication are separate operator actions; preparation never enables them."
prepare_stack_msg "Preserve existing ENCRYPTION_KEY, AUTH_SECRET and database credentials."
prepare_stack_end
# Restrict both the source and the generated Compose interpolation mirror.
chmod 600 stack.env .env
