FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc

LABEL org.opencontainers.image.title="rTorrent" \
      org.opencontainers.image.description="Current Alpine rTorrent daemon with a Unix SCGI socket" \
      org.opencontainers.image.source="https://github.com/rakshasa/rtorrent"

RUN apk add --no-cache ca-certificates rtorrent tzdata \
    && addgroup -g 1001 download \
    && adduser -D -H -u 1001 -G download download

USER 1001:1001
WORKDIR /home/download
ENTRYPOINT ["/usr/bin/rtorrent"]
