FROM golang:1.26@sha256:c1bc3620b0460d97001977fadbe8d0e94d7be5cbb064f4f6b268d95375c3ac71 AS build
WORKDIR /src
ADD --checksum=sha256:e837284c3e283d7de1441b55606bd54ecc10bb6c81abed5a96b9e6836d7d3a2a https://codeload.github.com/everywall/ladder/tar.gz/refs/tags/v0.0.23 /tmp/ladder.tar.gz
RUN tar -xzf /tmp/ladder.tar.gz --strip-components=1 -C /src && rm /tmp/ladder.tar.gz
COPY patches/rendered-page.patch /tmp/rendered-page.patch
RUN echo "4a2bb0a5fcbea08fe1907d2eddee2b016190e9e888240c88e6faf2ad7c4bfcff  handlers/proxy.go" | sha256sum -c - \
    && git apply /tmp/rendered-page.patch
COPY patches/rendered_page_test.go handlers/rendered_page_test.go
RUN go test ./handlers -run TestRenderedPage -count=1 \
    && CGO_ENABLED=0 go build -ldflags="-X ladder/handlers.version=v0.0.23-rendered-page" -o /ladder cmd/main.go

FROM gcr.io/distroless/static-debian13:nonroot@sha256:25ac8f0c3b2334a9eb05452266bd4697864a8c8ef0ef71e5e6480d7f92868329
WORKDIR /app
COPY --from=build /ladder /app/ladder
ENTRYPOINT ["/app/ladder"]
