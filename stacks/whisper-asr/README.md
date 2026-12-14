# Whisper ASR webservice

Transcription HTTP API (audio → text) using Whisper, **faster-whisper**, or WhisperX. The native endpoint is `/asr`.

**GitHub:** https://github.com/ahmetoner/whisper-asr-webservice  
**Image:** `onerahmet/openai-whisper-asr-webservice:latest` (CPU) or `...:latest-gpu` with NVIDIA

## Quick start

1. `./prepare-stack.sh`
2. Tune **`ASR_MODEL`** / **`ASR_ENGINE`** in `stack.env` (see `stack.env.example`).
3. `docker compose --env-file stack.env up -d`
4. Caddy snippet → `https://stt.example.com` (internal try first with `*.home` / `*.local` blocks in the example).

## Integration

| Client | Hint |
|--------|------|
| **OpenAI-compatible clients** | Use LiteLLM's `POST /v1/audio/transcriptions` with a virtual key and a model alias for your configured Whisper checkpoint. |
| **Native clients** | POST audio to `/asr` on port **9000** using the multipart `audio_file` field. [Upstream API](https://ahmetoner.github.io/whisper-asr-webservice) |

For LiteLLM, start the adapter with `docker compose --env-file stack.env up -d --no-deps whisper-openai` after Whisper is running. Register a model such as `whisper-base-faster-whisper` with provider model `openai/whisper-base`, base URL `http://whisper-openai:9001/v1`, dummy upstream key `unused`, mode `audio_transcription`, and zero local pricing. The adapter uses the checkpoint already configured by `ASR_MODEL`. It accepts audio up to 25 MiB and supports `json`, `verbose_json`, `text`, `srt`, and `vtt` output. The adapter has Docker-only access and uses the existing `ai-backend` network.

## GPU

For faster inference, switch the image to **`onerahmet/openai-whisper-asr-webservice:latest-gpu`**, set **`ASR_DEVICE=cuda`**, install the **NVIDIA Container Toolkit**, and add the same **`deploy.resources.reservations.devices`** NVIDIA block used in `stacks/ollama/docker-compose.yml`.

## Portainer

Compose path `stacks/whisper-asr/docker-compose.yml`; attach **`ai-backend`** and **`ingress-admin`**; no secrets required beyond optional tuning in `stack.env`.
