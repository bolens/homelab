# Narrow workaround for the v2026.1106.0 Codex shell credential allowlist.
FROM ghcr.io/paperclipai/paperclip:2026.1214.0@sha256:c02c4afdcd7557abb4c710fad5c0a8dd0c2d03fe5780e6444ba08775b93c13fc
COPY patches/codex-git-broker.mjs /tmp/codex-git-broker.mjs
RUN node /tmp/codex-git-broker.mjs && rm /tmp/codex-git-broker.mjs
