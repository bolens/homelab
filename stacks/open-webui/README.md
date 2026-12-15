# Open WebUI Stack

Self-hosted chat interface for Ollama and OpenAI-compatible APIs. It can run without an internet connection when configured with local providers.

**Website:** https://openwebui.com
**Docs:** https://docs.openwebui.com
**GitHub:** https://github.com/open-webui/open-webui
**Docker image:** https://github.com/open-webui/open-webui/pkgs/container/open-webui
**Releases:** https://github.com/open-webui/open-webui/releases

## Features

- **Multi-Provider Support**: Ollama, OpenAI, Anthropic, Google, and more
- **RAG Integration**: Local RAG with 9+ vector database options
- **Web Search**: 15+ supported search providers
- **Voice/Video**: Speech-to-text and text-to-speech support
- **Image Generation**: DALL-E, Stable Diffusion, ComfyUI integration
- **Multi-User**: Role-based access control
- **Responsive Design**: Works on desktop and mobile
- **PWA Support**: Progressive Web App for mobile

## Setup

1. Run `./prepare-stack.sh` (prepares config and ensures `ai-backend` plus `ingress-public`).

2. Configure Ollama connection:
   - If Ollama is on the same Docker network: `OLLAMA_BASE_URL=http://ollama:11434`
   - If Ollama is on host: `OLLAMA_BASE_URL=http://host.docker.internal:11434`

3. (Optional) Configure OpenAI API key if you want to use OpenAI directly:
   ```bash
   OPENAI_API_KEY=sk-your-api-key-here
   ```

4. (Optional) Generate security keys for production:
   ```bash
   openssl rand -base64 32  # For WEBUI_SECRET_KEY
   openssl rand -base64 32  # For WEBUI_JWT_SECRET_KEY
   ```

5. Set your hostname in `caddy_snippet.conf`.

6. Start the stack:
   ```bash
   docker compose up -d
   ```

## Usage

Once running, Open WebUI is available via Caddy (for example `open-webui.home`, `open-webui.example.com`, or `chat.example.com`). No host ports are exposed.

### Initial setup

1. Open the web UI at `http://localhost:3000`
2. Create your first admin account
3. Configure AI providers in Settings
4. Start chatting!

### AI providers

Open WebUI supports:
- **Ollama** (local models) - Recommended for privacy
- **OpenAI** (GPT-3.5, GPT-4, etc.)
- **Anthropic** (Claude)
- **Google** (Gemini)
- **Azure OpenAI**
- **OpenRouter**
- Other OpenAI-compatible providers

Configure providers in Settings → Connections after login.

### Ollama model management (install & maintain models)

Open WebUI can manage your Ollama models so you don't need `docker exec`:

- **Settings → Connections → Ollama → Manage** (wrench icon): pull new models, see installed models, and configure the Ollama connection.
- In chat, when you pick a model that isn't installed, Open WebUI can prompt you to download it.

Use this as your web UI for installing and maintaining Ollama models.

### Features

#### RAG (Retrieval Augmented Generation)
- Upload documents to your library
- Use `#` command in chat to reference documents
- Supports PDFs, text files, images, and more

For local hybrid retrieval, enable **Hybrid Search** in Admin Settings →
Documents. Select **External** as the reranking engine, use
`bge-reranker-v2-m3` as the model, and point the reranker at
`http://litellm:4000/v1/rerank`. Store the dedicated key in the Open WebUI
Infisical project as `LITELLM_RERANK_API_KEY`. Scope it to that model and the
rerank route. This uses the existing document embeddings and sends candidate
passages to [the local Infinity reranker](../infinity/README.md).

#### Web search
- Enable web search in chat settings
- Supports SearXNG, Google, Brave, Kagi, and more
- Automatically injects search results into context

For LiteLLM-backed search, select **Perplexity Search** in Admin Settings → Web
Search and set its API URL to `http://litellm:4000/v1/search/searxng-web`.
Use a dedicated LiteLLM key with an allowed route and search-tool grant for
`searxng-web`. Store the key in the Open WebUI Infisical project as
`LITELLM_SEARCH_API_KEY` and enter it in the connector's API key field.
Open WebUI sends the configured **Search Result Count** as `max_results` for
each query. See [LiteLLM's SearXNG result limit](../litellm/README.md#searxng-result-limit).

#### Voice & Video

For local voice through LiteLLM, store a virtual key scoped to
`whisper-base-faster-whisper` and `kokoro-82m` in the Open WebUI Infisical project.
In Admin Settings → Audio, use the OpenAI-compatible engine for both sections and set
the API base to `http://litellm:4000/v1`. Select `whisper-base-faster-whisper` for
transcription and `kokoro-82m` with voice `af_heart` for speech. Standard voice mode
uses those audio settings and the chat's selected model. Saved Admin settings take
precedence over environment defaults.
- Speech-to-text with Whisper, OpenAI, Deepgram, Azure
- Text-to-speech with Azure, ElevenLabs, OpenAI, Transformers

#### Image generation
- DALL-E 3/2
- Stable Diffusion (local)
- ComfyUI (local)
- GPT-Image-1

## Configuration

### Connecting to Ollama

If you're running Ollama in another Docker stack:
1. Add Ollama to the shared `ai-backend` network
2. Set `OLLAMA_BASE_URL=http://ollama:11434` in `stack.env`

For shared Ollama backend and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

### LiteLLM proxy (optional)

To route **OpenAI-compatible** traffic (cloud + Ollama) through the homelab **[litellm](../litellm/README.md)** stack:

1. Deploy **litellm** on `ai-backend` and set `LITELLM_MASTER_KEY` in `stacks/litellm/stack.env`.
2. In **Open WebUI** `stack.env`, set `OPENAI_API_BASE_URL=http://litellm:4000/v1` and `OPENAI_API_KEY` to a dedicated LiteLLM virtual key.
3. In the Open WebUI UI, enable the OpenAI connection and pick models exposed by LiteLLM.

### Database options

Open WebUI uses SQLite by default. For production, you can configure:
- PostgreSQL
- Cloud storage backends (S3, GCS, Azure Blob)

See Open WebUI documentation for advanced database configuration.

### Authentication

- **Signups**: Control with `ENABLE_SIGNUP` (default: true)
- **Default Role**: Set with `DEFAULT_USER_ROLE` (user/admin)
- **OAuth**: Configure in Settings → Authentication
- **LDAP/AD**: Available for enterprise deployments

## Troubleshooting

### Ollama connection issues
- Verify Ollama is accessible at the configured URL
- Check network connectivity between containers
- Ensure Ollama is running and models are available
- Try `http://host.docker.internal:11434` if on same host

### Permission issues
- Ensure data directory has proper permissions
- Container runs as non-root user

### Database issues
- Check data directory is writable
- Verify disk space is available
- For SQLite issues, check file permissions

## Resource limits and backup

- Compose includes baseline `cpus`/`mem_limit` caps so Open WebUI does not monopolize host resources.
- Persistent state is stored in Docker volume `open_webui_data`; include it in backups.
- Recommended cadence: daily for active family usage, and always before image upgrades.

## Advanced configuration

### Using CUDA image

For GPU acceleration with Ollama, you can use the CUDA image:
```yaml
image: ghcr.io/open-webui/open-webui:cuda
```

### Using bundled Ollama

For a single-container setup with Ollama included:
```yaml
image: ghcr.io/open-webui/open-webui:ollama
```

## Documentation

For more information, visit: https://docs.openwebui.com

## Portainer

Preserve the full private Compose selection, including storage/cache overrides,
in `stack.env` before preparation refreshes `.env`. Retain `open_webui_data` for
database-backed connections and defaults. See
[AI settings persistence](../../documents/AI-SETTINGS-PERSISTENCE.md).

1. Run `./prepare-stack.sh` on the Docker host before deployment.
2. In Portainer, use **Stacks** -> **Add stack** -> **Repository** and set compose path to `stacks/open-webui/docker-compose.yml` (preferred).
3. If you deploy by pasting compose, mirror values from `stack.env` in Portainer environment variables.
4. Keep this stack behind Caddy/Cloudflare Access and do not publish host ports from this compose file.

For the optional ChatGPT account upstream, append a separate connection to the existing connection list with base URL `http://litellm:4000/v1` and a dedicated LiteLLM `internal_user` key restricted to `chatgpt-personal`. Keep current cloud, Ollama, embedding and speech settings. Existing database-backed settings take precedence over environment defaults. Back up the full data volume with the app stopped, verify an isolated SQLite copy and file hashes, then preserve user/chat records and all unrelated configuration when adding the connection. Verify native model discovery after restarting the same image.
