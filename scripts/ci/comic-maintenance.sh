#!/usr/bin/env bash
set -euo pipefail
[[ $(git rev-parse HEAD) == "$CI_COMMIT_SHA" ]]
RUNNER_TEMP=$(mktemp -d)
trap 'rm -rf -- "$RUNNER_TEMP"' EXIT
image=$(awk '$1 == "FROM" {print $2; exit}' stacks/komga/normalizer/Dockerfile)
[[ "$image" == *@sha256:* ]]
docker pull "$image"
source_map="$RUNNER_TEMP/comic-maintenance-public-sources.json"
python3 scripts/run-private-comic-controls.py inventory worker "$source_map"
docker run --rm --pull=never --network=none --read-only --user=1000:1000 \
  --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=64 --memory=768m \
  --tmpfs /tmp:rw,size=256m,mode=1777 -e PYTHONDONTWRITEBYTECODE=1 \
  -e ARCHIVING_UTILS_BIN=/opt/archiving-utils/bin/archiving-utils \
  --mount "type=bind,src=$PWD/stacks/komga/normalizer,dst=/app,readonly" \
  --mount "type=bind,src=$PWD/scripts/run-private-comic-controls.py,dst=/ci-controls.py,readonly" \
  --mount "type=bind,src=$source_map,dst=/ci-source-map.json,readonly" \
  --entrypoint python3 "$image" -I -B /ci-controls.py worker
