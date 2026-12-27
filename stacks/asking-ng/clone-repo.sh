#!/usr/bin/env bash
# Check out the pinned asking-ng revision into ./repo, the Docker build context.
# The source repository is private: set ASKING_NG_REPO_URL to its clone URL
# (only needed for the first clone; later runs reuse repo's origin).
# Development happens in a separate checkout, never in ./repo.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
REVISION="${ASKING_NG_REVISION:-e1f2c4d5fe34085941e1b35b4773af4132c3e5e9}"

if [ -d repo/.git ]; then
  if [ -n "$(git -C repo status --porcelain --untracked-files=no)" ]; then
    echo "[clone-repo] repo/ has modified tracked files; it is a build checkout, not a workspace. Move the changes to the development checkout and reset repo/." >&2
    exit 1
  fi
  git -C repo fetch --quiet origin "$REVISION"
else
  url="${ASKING_NG_REPO_URL:?set ASKING_NG_REPO_URL to the asking-ng clone URL}"
  git init --quiet repo
  git -C repo remote add origin "$url"
  git -C repo fetch --quiet --depth 1 origin "$REVISION"
fi
git -C repo checkout --quiet --detach "$REVISION"
echo "[clone-repo] repo/ at $(git -C repo rev-parse --short HEAD)"
