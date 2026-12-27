#!/usr/bin/env bash
set -euo pipefail
[[ $(git rev-parse HEAD) == "$CI_COMMIT_SHA" ]]
# Qualification builds stay local to the disposable VM. Publication remains hosted.
RUNNER_TEMP=$(mktemp -d)
builder=woodpecker-qualification
docker buildx create --name "$builder" --driver docker-container
trap 'docker buildx rm "$builder"; rm -rf -- "$RUNNER_TEMP"' EXIT
for name in comic-normalizer unbound-exporter; do
    row=$(jq -ce --arg name "$name" '[.[] | select(.image == $name)] | if length == 1 then .[0] else error("inventory mismatch") end' .github/custom-images.json)
    context=$(jq -er .context <<<"$row")
    file=$(jq -er .dockerfile <<<"$row")
    docker buildx build --builder "$builder" --provenance=mode=max --sbom=true \
        --output "type=oci,dest=$RUNNER_TEMP/$name.tar" --file "$file" "$context"
    test -s "$RUNNER_TEMP/$name.tar"
done
