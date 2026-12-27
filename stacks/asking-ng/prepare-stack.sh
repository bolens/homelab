#!/usr/bin/env bash
# Prepare local files before first deploy. Safe to re-run: existing stack.env and caddy_snippet.conf are not overwritten.
set -euo pipefail

_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"

prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_sync_dotenv_from_stack_env

prepare_stack_msg "stack-specific steps..."
if [ ! -f repo/package.json ]; then
  prepare_stack_msg "run ./clone-repo.sh (with ASKING_NG_REPO_URL set) before docker compose build."
else
  prepare_stack_msg "repo/ is present; ./clone-repo.sh moves it to the pinned revision, then docker compose build && docker compose up -d."
fi
prepare_stack_end
