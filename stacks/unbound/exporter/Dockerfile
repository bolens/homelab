FROM alpine:3.24.4@sha256:3f4d6b32e26703c6082839234f43769d5046b3ac7c910033911d1e71d8cd630a AS build
ARG EXPORTER_VERSION=0.6.0
ARG EXPORTER_SHA256=ab70ac07aa58761d4a1e8a92dff5dca1fe47bdf2b80cea8e307c3a3aa91846c3
RUN apk add --no-cache go curl ca-certificates \
    && curl --fail --show-error --location \
       "https://github.com/letsencrypt/unbound_exporter/archive/refs/tags/v${EXPORTER_VERSION}.tar.gz" -o /tmp/source.tar.gz \
    && echo "${EXPORTER_SHA256}  /tmp/source.tar.gz" | sha256sum -c - \
    && mkdir /source && tar -xzf /tmp/source.tar.gz --strip-components=1 -C /source \
    && cd /source && CGO_ENABLED=0 go build -buildvcs=false -trimpath -o /unbound_exporter .
FROM scratch
COPY --from=build /unbound_exporter /unbound_exporter
USER 1000:1000
EXPOSE 9167
ENTRYPOINT ["/unbound_exporter"]
