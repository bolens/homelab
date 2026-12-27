#!/usr/bin/env bash
# Copy only what Caddy imports from the stacks folder into the one folder it may read: sync-snippets.sh [--check]
# The stacks folder also holds every stack's secrets, so Caddy must never mount it. Run this before each reload.
set -euo pipefail
stacks=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
stacks=${CADDY_STACKS_DIR:-$stacks}
target="$stacks/caddy/.snippets"
# Folders with sockets or sites that a private Compose file mounts over the copy, for example ".panels .site".
folders=${CADDY_EXTRA_FOLDERS:-}

shopt -s nullglob
snippets=("$stacks"/*/caddy_snippet.conf)
# An empty import is only a warning to Caddy, and a reload would drop every site.
((${#snippets[@]})) || { echo "No snippets in $stacks. Nothing was changed." >&2; exit 1; }

# An allow list. Links are skipped, so a snippet cannot bring in another file.
rules=(--recursive --perms --times --prune-empty-dirs --delete --delete-excluded
  --filter='protect /caddy/.*/' --filter='protect /caddy/.*/**' --include='/*/' --include='/*/caddy_snippet.conf'
  --include='/caddy/router-log-download.caddy' --include='/caddy/router-log-download/'
  --include='/caddy/router-log-download/index.html' --include='/caddy/router-log-download/download.mjs' --exclude='*')
if [[ ${1-} == --check ]]; then
  changes=$(rsync "${rules[@]}" --dry-run --itemize-changes "$stacks/" "$target/" | grep -vE '^\.d' || true)
  [[ -z $changes ]] || { printf 'Caddy still has older copies. Run %s\n%s\n' "$0" "$changes" >&2; exit 1; }
  exit 0
fi

mkdir -p -- "$target/caddy"
chmod 0700 "$target"
for name in $folders; do
  [[ $name =~ ^\.[A-Za-z0-9-]+$ ]] || { echo "Unexpected folder name: $name" >&2; exit 1; }
  mkdir -p -- "$target/caddy/$name"
done
rsync "${rules[@]}" "$stacks/" "$target/"
