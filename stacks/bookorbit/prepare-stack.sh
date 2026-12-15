#!/usr/bin/env bash
set -euo pipefail
_PREPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$_PREPDIR/../../scripts/prepare-stack-lib.sh"
prepare_stack_begin "$_PREPDIR"
prepare_stack_copy_env
prepare_stack_copy_caddy
prepare_stack_ensure_dir_from_env AUDIOBOOKS_PATH /path/to/media/audiobooks require-existing
prepare_stack_ensure_dir_from_env EBOOKS_PATH /path/to/media/books require-existing
prepare_stack_ensure_dir_from_env COMICS_PATH /path/to/media/comics require-existing
prepare_stack_ensure_dir_from_env MANGA_PATH /path/to/media/manga require-existing
prepare_stack_ensure_docker_network "ingress-admin"
prepare_stack_msg "Optional extra ebooks: verify both source directories and use docker-compose.extra-ebooks.yml."
prepare_stack_end
