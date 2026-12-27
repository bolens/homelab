FROM alpine:3.25.0@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc

ARG RUTORRENT_VERSION=5.3.29
ARG RUTORRENT_SHA256=b857f6a1628e18081e91792af662fa543579242d24d4a0f1a79af9ecb1c6b7bd

LABEL org.opencontainers.image.title="ruTorrent" \
      org.opencontainers.image.description="ruTorrent web UI only, for an external rTorrent SCGI socket" \
      org.opencontainers.image.source="https://github.com/Novik/ruTorrent" \
      org.opencontainers.image.version="${RUTORRENT_VERSION}"

RUN apk add --no-cache ca-certificates curl tzdata \
        php85 php85-ctype php85-curl php85-mbstring php85-openssl php85-simplexml php85-sockets php85-xml \
    && ln -sf /usr/bin/php85 /usr/local/bin/php \
    && addgroup -g 1001 download \
    && adduser -D -H -u 1001 -G download download \
    && curl -fsSL -o /tmp/rutorrent.tar.gz \
        "https://github.com/Novik/ruTorrent/archive/refs/tags/v${RUTORRENT_VERSION}.tar.gz" \
    && echo "${RUTORRENT_SHA256}  /tmp/rutorrent.tar.gz" | sha256sum -c - \
    && mkdir -p /var/www/rutorrent \
    && tar -xzf /tmp/rutorrent.tar.gz -C /var/www/rutorrent --strip-components=1 \
    && rm /tmp/rutorrent.tar.gz \
    && chown -R 1001:1001 /var/www/rutorrent/share \
    && printf 'variables_order = "EGPCS"\nmemory_limit = 256M\n' > /etc/php85/conf.d/99-rutorrent.ini

ENV PHP_CLI_SERVER_WORKERS=4
USER 1001:1001
WORKDIR /var/www/rutorrent
EXPOSE 8080
CMD ["php", "-S", "0.0.0.0:8080", "-t", "/var/www/rutorrent"]
