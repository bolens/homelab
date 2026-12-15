#!/usr/bin/env bash
set -euo pipefail
[[ $(git rev-parse HEAD) == "$CI_COMMIT_SHA" ]]
# Git tracks executable bits, but the agent's umask can leave sources
# group-writable. Tighten the disposable checkout before COPY and inventory.
find stacks/mylar3/config -type f -perm /022 -exec chmod go-w -- {} +
image=$(awk '$1 == "FROM" {print $2; exit}' stacks/mylar3/Dockerfile)
[[ "$image" == *@sha256:* ]]
# LSCR redirects to GHCR, which can throttle shared hosted runners.
# LinuxServer's official Docker Hub mirror serves the same pinned digest.
if [[ "$image" == lscr.io/linuxserver/*@sha256:* ]]; then
  image="docker.io/${image#lscr.io/}"
fi
docker pull "$image"
# The exact-origin gate requires current helpers installed at the
# application path; a pristine upstream base has none of them.
docker build --network=none --file - --tag mylar-ci-installed stacks/mylar3 <<EOF
FROM $image
COPY config/ /opt/mylar3-fixes/
RUN --network=none python3 /opt/mylar3-fixes/apply_patches.py /app/mylar3/mylar && chmod 0644 /app/mylar3/mylar/config.py && python3 -I -B /opt/mylar3-fixes/protected_image_sources.py --normalize /app/mylar3/mylar && chmod 0755 /app/mylar3/Mylar.py
EOF
stacks/mylar3/verify-image.sh mylar-ci-installed
