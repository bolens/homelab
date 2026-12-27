# Paperless-AI next

AI-assisted classification and OCR rescue workflows for `paperless-ngx`.

**Docs:** https://paperless-ai-next.admon.me

**Image:** https://hub.docker.com/r/admonstrator/zettelrobbe

**Repo:** https://github.com/admonstrator/zettelrobbe

## Dependencies

- `paperless-ngx` stack (API token required)
- `ollama` stack (for local LLM inference)
- Shared `document-services` network for the Paperless API
- Shared `ai-backend` network for Ollama
- `ingress-sensitive` for Caddy

## Quick start

1. Prepare local files:
   - `./prepare-stack.sh`
2. Edit `stack.env`:
   - Set `PAPERLESS_API_TOKEN`
   - Keep `PAPERLESS_API_URL` and `PAPERLESS_BASE_URL` on
     `http://paperless-ngx:8000`
   - Set `PAPERLESS_PUBLIC_URL` to the browser-facing HTTPS URL
   - Set `OLLAMA_API_URL` and `OLLAMA_MODEL`
3. Start:
   - `docker compose --env-file stack.env up -d`
4. Open:
   - `https://paperless-ai.example.com` (via Caddy)

## Arcane

Repository compose path `stacks/paperless-ai-next/docker-compose.yml`; ensure
**`document-services`**, **`ai-backend`**, and **`ingress-sensitive`** exist; ensure
external volume `paperless-ai-next_paperless_ai_next_data` exists. Run
`./prepare-stack.sh` on the host before deploy.

## Notes

- `ALLOW_REMOTE_SETUP=yes` is useful during first setup only; set it to `no` after onboarding.
- Keep `COOKIE_SECURE_MODE=auto` when serving via HTTPS behind Caddy.

## Reviewed patch-engine image

Metadata validation rejects malformed AI responses before applying document metadata. The ordinary `metadata-validation` recipe publishes to GHCR; images with enterprise or other restricted recipes belong in Harbor.

`stack.env.example` selects a qualified image through `PAPERLESS_AI_NEXT_IMAGE`. Copy the example to `stack.env` and use the existing preparation workflow, or pass `--env-file stack.env` for Compose interpolation. Leaving the variable unset uses the pinned upstream image in Compose, which keeps supplier updates visible. Promote a tested manifest digest; publishing an image does not deploy it. Keep custom recipe images outside automatic upstream-image replacement.

Before adoption, take a consistent encrypted backup and verify an isolated restore with the matching database engines. Preserve the active deployment owner, credentials, volumes, networks and workers; update only the application image.
The reviewed image follows the upstream rename from Paperless-AI-next to Zettelrobbe. Rehearse that migration against a network-isolated restore with automatic processing disabled. Preserve users, credentials, processing history, runtime configuration and the production processing schedule.
