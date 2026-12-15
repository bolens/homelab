# syntax=docker/dockerfile:1
# Build from spotify/docker-gc source – eeacms/docker-gc uses legacy manifest
# format unsupported by containerd v2.1+
FROM alpine:3.25@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc

RUN apk add --no-cache bash coreutils docker-cli docker-cli-buildx patch

# Spotify docker-gc script (patched for per-resource DRY_RUN, GRACE_PERIOD)
# renovate: datasource=git-refs packageName=https://github.com/spotify/docker-gc.git currentValue=master
ARG DOCKER_GC_COMMIT=1e4dbcf1f683670432914be6701d22a0da82a530
ADD --checksum=sha256:55cc6862dcba27feddbd5d1f57f446d1d22cb3e92840ae02281e174e9d3c7497 \
    https://raw.githubusercontent.com/spotify/docker-gc/${DOCKER_GC_COMMIT}/docker-gc /docker-gc
COPY docker-gc.patch /docker-gc.patch
RUN chmod +x /docker-gc && \
    patch -p0 -d / < /docker-gc.patch && rm /docker-gc.patch

COPY entrypoint.sh /entrypoint.sh
COPY builder-cache-guard.sh /builder-cache-guard.sh
RUN chmod +x /entrypoint.sh /builder-cache-guard.sh \
    && /builder-cache-guard.sh >/dev/null

VOLUME /var/lib/docker-gc

ENTRYPOINT ["/entrypoint.sh"]
