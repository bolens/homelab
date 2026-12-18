# syntax=docker/dockerfile:1
# Build context: stacks/kavita/independent. Linux amd64 only.
FROM mcr.microsoft.com/dotnet/sdk:10.0.405-noble@sha256:1c547a334138af68cb39bc40ac7cb312d805818994691ac7bd4548340947a0fa AS source
RUN apt-get update && apt-get install -y --no-install-recommends git python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /source
RUN git init . && git remote add origin https://github.com/Kareadita/Kavita.git \
    && git fetch --depth=1 origin 879b8b73eb41d66f88dde8eb874cc99a3397eb11 \
    && test "$(git rev-parse FETCH_HEAD)" = 879b8b73eb41d66f88dde8eb874cc99a3397eb11 \
    && git checkout --detach FETCH_HEAD
COPY patch_source.py source.sha256 IndependentProvider.cs IndependentScrobblePolicy.cs independent-actions.ts IndependentOAuth.cs OAuthController.methods.txt ScrobblingService.independent.txt IndependentWantToReadMatcher.cs WantToReadSyncService.independent.txt /patch/
RUN python3 /patch/patch_source.py /source

FROM node:26.15.0-bookworm-slim@sha256:4a5807762790d6e489c993634938788d597859e636be4c5219f4f3690119ba2f AS web
WORKDIR /source/UI/Web
COPY --from=source /source/UI/Web/ ./
RUN npm ci --legacy-peer-deps && npm run prod

FROM source AS publish
COPY --from=web /source/UI/Web/dist/browser/ /source/Kavita.Server/wwwroot/
RUN dotnet publish Kavita.Server/Kavita.Server.csproj -c Release \
    --self-contained true --runtime linux-x64 -o /payload \
    && mv /payload/Kavita.Server /payload/Kavita \
    && rm -rf /payload/config /payload/BuildHost-net472 /payload/BuildHost-netcore \
    && cp LICENSE /payload/LICENSE.txt
COPY NOTICE /payload/INDEPENDENT-NOTICE.txt

FROM lscr.io/linuxserver/kavita@sha256:f30b05e51a96416742f4e731fdd073796f26a6331969b7bc19fc58ed793aecb0
LABEL org.opencontainers.image.title="Kavita independent provider integration" \
      org.opencontainers.image.version="v0.9.1.4-independent.3" \
      org.opencontainers.image.revision="879b8b73eb41d66f88dde8eb874cc99a3397eb11" \
      org.opencontainers.image.licenses="GPL-3.0"
# Preserve LinuxServer s6, PUID/PGID, defaults, and config symlink. No runtime state in image.
RUN test "$(readlink /app/kavita/config)" = /config \
    && find /app/kavita -mindepth 1 -maxdepth 1 ! -name config -exec rm -rf {} +
COPY --from=publish --chown=abc:abc /payload/ /app/kavita/
RUN test "$(readlink /app/kavita/config)" = /config \
    && chmod +x /app/kavita/Kavita
