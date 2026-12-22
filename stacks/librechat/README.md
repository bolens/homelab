# LibreChat Stack

Self-hosted chat interface for multiple AI providers, agents, MCP tools, code
execution, search, and image generation.

**Website:** https://www.librechat.ai
**Docs:** https://www.librechat.ai/docs
**GitHub:** https://github.com/LibreChat-AI/LibreChat
**Docker image:** https://github.com/LibreChat-AI/LibreChat/pkgs/container/librechat
**Releases:** https://github.com/LibreChat-AI/LibreChat/releases

## Features

- **Multi-Provider Support**: OpenAI, Anthropic, Google, Azure, Ollama, and more
- **Agents & Tools**: Build custom AI agents with MCP support
- **Code Interpreter**: Secure sandboxed code execution
- **Web Search**: Internet search integration
- **Image Generation**: DALL-E, Stable Diffusion, Flux
- **Artifacts**: Generate React, HTML, and Mermaid diagrams
- **Multi-User**: Secure authentication with OAuth2, LDAP, Email
- **Presets**: Create and share custom presets
- **Conversation Management**: Search, import, export conversations

## Setup

1. Run `./prepare-stack.sh` (creates local config and ensures `ai-backend` plus `ingress-public`).

2. **IMPORTANT**: Generate secure JWT secrets:
   ```bash
   openssl rand -base64 32  # For JWT_SECRET
   openssl rand -base64 32  # For JWT_REFRESH_SECRET
   ```
   Update `JWT_SECRET` and `JWT_REFRESH_SECRET` in `stack.env`.

3. Ensure the config files exist (included in this stack):
   - `config/librechat.yaml` – app config (edit for custom endpoints, UI, etc.)
   - `config/auth.json` – service keys for social login (empty `{}` by default; app can write to it)

4. Generate and set MongoDB and Redis passwords (and JWT secrets if not done in step 2):
   ```bash
   # MongoDB root password
   openssl rand -base64 24
   # Redis password
   openssl rand -base64 24
   ```
   Update `MONGO_INITDB_ROOT_PASSWORD` and `REDIS_PASSWORD` in `stack.env` with the outputs. For JWT secrets (step 2), use `openssl rand -base64 32` for both `JWT_SECRET` and `JWT_REFRESH_SECRET`.

5. (Optional) Configure Ollama connection:
   - If Ollama is on the same Docker network: `OLLAMA_BASE_URL=http://ollama:11434`
   - If Ollama is on host: `OLLAMA_BASE_URL=http://host.docker.internal:11434`

6. (Optional) Configure OpenAI API key if you want to use OpenAI directly:
   ```bash
   OPENAI_API_KEY=sk-your-api-key-here
   ```

7. Start the stack (access via Caddy reverse proxy; no host port by default):
   ```bash
   docker compose --env-file stack.env up -d
   ```

## Usage

Once running, access LibreChat via your Caddy reverse proxy (e.g. `https://librechat.yourdomain.com`).

### Initial setup

1. Open the web UI at your LibreChat URL (e.g. behind Caddy)
2. Create your first admin account
3. Configure AI providers in Settings
4. Start chatting!

### AI providers

LibreChat supports:
- **Ollama** (local models) - Recommended for privacy
- **OpenAI** (GPT-3.5, GPT-4, GPT-4o, o1, GPT-5)
- **Anthropic** (Claude)
- **Google** (Gemini)
- **Azure OpenAI**
- **AWS Bedrock**
- **Groq**
- **DeepSeek**
- **Mistral**
- **OpenRouter**
- Other OpenAI-compatible providers

Configure providers in Settings → Endpoints after login.

### Key features

#### Agents & Tools
- Build custom AI agents with no-code interface
- MCP (Model Context Protocol) support
- Agent marketplace
- Share agents with users/groups

#### Code interpreter
- Secure sandboxed execution
- Supports Python, Node.js, Go, C/C++, Java, PHP, Rust, Fortran
- File upload/download support
- Fully isolated execution

#### Web search
- Search the internet and inject results into context
- Multiple search providers
- Customizable reranking

To use LiteLLM's `searxng-web` and local BGE reranker from the composer, enable
the `litellm-local` MCP server. Merge
`config/litellm-tools.yaml.example` into the private LibreChat configuration.
Store `LITELLM_SEARCH_API_KEY` and `LITELLM_RERANK_API_KEY` in the LibreChat
Infisical project's `prod:/`. Scope the first key to `searxng-web` and the
second to `bge-reranker-v2-m3` on `/v1/rerank`.

Run `python3 stage-infisical-tools.py PROJECT_ID --output .secrets/infisical-litellm-tools.env`
with an authenticated Infisical CLI. Include
`docker-compose.litellm-tools.yml` alongside the base Compose file and
redeploy LibreChat. The cache is kept private for restarts.

Select **litellm-local** under **MCP Servers** in the composer. The
`local_web_search` tool returns source links and reranks search snippets
locally. Set `max_results` to a number from 1 to 20. The default is 3.
Use `local_rerank` to rank supplied text passages independently. These tools
use snippets and do not retrieve full pages.

#### Image generation
- DALL-E 3/2
- Stable Diffusion
- Flux
- GPT-Image-1
- Image-to-image editing

#### Artifacts
- Generate React components
- Create HTML pages
- Draw Mermaid diagrams
- All generated in chat

## Configuration

### Connecting to Ollama

If you're running Ollama in another Docker stack:
1. Add Ollama to the shared `ai-backend` network
2. Set `OLLAMA_BASE_URL=http://ollama:11434` in `stack.env`

For shared Ollama backend and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

### Authentication

- **Registration**: Control with `ALLOW_REGISTRATION` (default: true)
- **Social Login**: Enable Google/Microsoft with respective env vars
- **OAuth2**: Configure in Settings → Authentication
- **LDAP**: Available for enterprise deployments

### Security

- **JWT Secrets**: Must be set for production deployments
- **Passwords**: Change default MongoDB and Redis passwords
- **Domain**: Update `DOMAIN_CLIENT` and `DOMAIN_SERVER` for production

## Troubleshooting

### MongoDB connection issues
- Check MongoDB is healthy: `docker ps | grep mongodb`
- Verify credentials match in `stack.env`
- Check MongoDB logs: `docker logs librechat-mongodb`

Some MongoDB images reject fixed kernels because of an over-broad kernel check
tracked as `SERVER-125742`. The base Compose file keeps this safety check enabled.
Check `uname -r` and MongoDB's
[production notes](https://www.mongodb.com/docs/v8.0/administration/production-notes/)
before selecting the optional workaround. Never enable it on affected Linux
6.19 through 7.0.13 kernels. Upgrade those kernels instead.

On a verified fixed kernel, such as Linux 7.0.14 or newer, an image still affected
by the false rejection can use:

```bash
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.kernel-workaround.yml up -d
```

The override runs the official entrypoint through `setarch --uname-2.6`, retaining
initialization and permissions while changing the reported kernel release. Use
the same file selection for later deployments until the image includes
`SERVER-125742`, then remove the override from the deployment command.

### Redis connection issues
- Check Redis is healthy: `docker ps | grep redis`
- Verify password matches in `stack.env`
- Check Redis logs: `docker logs librechat-redis`

### Ollama connection issues
- Verify Ollama is accessible at the configured URL
- Check network connectivity between containers
- Ensure Ollama is running and models are available

### Config / auth.json errors
- Ensure `config/librechat.yaml` and `config/auth.json` exist. The stack ships with minimal defaults; edit `config/librechat.yaml` for custom endpoints and see [LibreChat config docs](https://www.librechat.ai/docs/configuration/librechat_yaml).

### Permission issues
- Ensure data directories have proper permissions
- Container runs as non-root user

## Advanced configuration

### Environment variables

LibreChat supports many environment variables for customization. See the official documentation for a complete list.

### Database options

While MongoDB is used by default, LibreChat can be configured to use other databases. See documentation for details.

### Config file (`config/librechat.yaml`)

The stack mounts a minimal `librechat.yaml` (v1.3.4). To add custom AI endpoints (Groq, Mistral, OpenRouter, etc.), edit `config/librechat.yaml` and restart. See the [config docs](https://www.librechat.ai/docs/configuration/librechat_yaml) and [example](https://www.librechat.ai/docs/configuration/librechat_yaml/example).

### Reverse proxy

This stack does not expose host ports; use a reverse proxy (Caddy, Nginx, Traefik) in front of LibreChat.

## Documentation

For more information, visit: https://www.librechat.ai/docs

## Updates

Compose pins v0.8.8 from the upstream `ghcr.io/librechat-ai/librechat` registry. The former personal namespace no longer receives new releases.

MongoDB 8.3.17 and Redis 8.12.1 are pinned by digest. The application requires stable `CREDS_KEY` and `CREDS_IV` values for stored provider credentials. Generate them only for a new deployment or after proving the prior deployment had no encryption values and no stored encrypted credentials. Preparation preserves existing configuration and does not generate replacement keys.

Before upgrading from v0.8.7, verify an isolated MongoDB restore and complete application-file backup, including persisted encryption credentials. Keep existing JWT values, `CREDS_KEY`, `CREDS_IV`, and generated credential files. With the application stopped, run the new image's `migrate:tenant-indexes:dry-run` script, review its result, then apply `migrate:tenant-indexes` before startup. Preserve providers, users, conversations, messages, and files. Follow the [upstream upgrade guidance](https://www.librechat.ai/docs/configuration/upgrade) and retain a compatible database backup for rollback.

## Optional ChatGPT OAuth through LiteLLM

The [openai-oauth stack](../openai-oauth/README.md) connects a separate account to LiteLLM. To add it here, append a custom endpoint named `ChatGPT OAuth` in the private LibreChat configuration, with `baseURL: http://litellm:4000/v1`, `apiKey: ${LITELLM_OAUTH_API_KEY}`, `models.default: [chatgpt-personal]`, and `models.fetch: true`. Set that environment variable to a dedicated LiteLLM `internal_user` key restricted to `chatgpt-personal`, rather than the proxy master key. Remove the optional custom endpoint when not using this backend. Preserve all existing providers and conversations. Verify application files and an isolated MongoDB restore before recreating the existing app with its current image. Retain writable upload/log paths and existing mount/network settings.

## Reviewed patch-engine image

Model-list guards remove invalid and duplicate IDs while preserving exact LiteLLM aliases and upstream user and endpoint authorization. The ordinary `model-list-guards` recipe publishes to GHCR; images with enterprise or other restricted recipes belong in Harbor.

`stack.env.example` selects a qualified image through `LIBRECHAT_IMAGE`. Copy the example to `stack.env` and use the existing preparation workflow, or pass `--env-file stack.env` for Compose interpolation. Leaving the variable unset uses the pinned upstream image in Compose, which keeps supplier updates visible. Promote a tested manifest digest; publishing an image does not deploy it. Keep custom recipe images outside automatic upstream-image replacement.

Before adoption, take a consistent encrypted backup and verify an isolated restore with the matching database engines. Preserve the active deployment owner, credentials, volumes, networks and workers; update only the application image.
Retain the MongoDB and Redis versions, encryption and JWT keys, mounted LibreChat configuration and scoped LiteLLM tools. Promote against the live upstream release; an older recipe build must not downgrade a newer running LibreChat.
