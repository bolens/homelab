# LiteLLM

OpenAI-compatible **LLM proxy** for Ollama, OpenAI, Anthropic, Azure, and [many other providers](https://docs.litellm.ai/docs/providers).

**Docs:** https://docs.litellm.ai/docs/proxy/docker_quick_start
**GitHub:** https://github.com/BerriAI/litellm
**Image:** `ghcr.io/berriai/litellm:v1.108.0`, pinned by digest in Compose

## Quick start

1. `./prepare-stack.sh`, creates local config and ensures `ai-backend` plus `ingress-public`.
2. Set **`LITELLM_MASTER_KEY`**, **`UI_USERNAME`**, **`UI_PASSWORD`**, and **`POSTGRES_PASSWORD`** (plus optional **`POSTGRES_USER`** / **`POSTGRES_DB`**) in `stack.env` (see `stack.env.example`). Use a unique bootstrap UI password separate from the master API key. Compose injects **`DATABASE_URL`** into the proxy container from those Postgres variables (bundled **`litellm-postgres`**); without a DB the Admin UI reports **"Not connected to DB!"**. The container reads **`UI_*`** from **`stack.env`** only (not from Compose `environment:` interpolation for those vars). Re-run **`./prepare-stack.sh`** after editing `stack.env` so **`.env`** stays aligned for bind-mount path interpolation (`LITELLM_CONFIG_FILE`).
3. Edit **`~/.config/litellm/config.yaml`** (or the path in **`LITELLM_CONFIG_FILE`**), default includes one Ollama model at `http://ollama:11434`; add models and `os.environ/...` API keys as needed.
4. `docker compose up -d` (after prepare, `.env` is a copy of `stack.env` with paths expanded for bind mounts)
5. Ensure **`stacks/litellm/caddy_snippet.conf`** is on the Caddy host (this repo's **`stacks/caddy`** compose bind-mounts **`../../stacks`** to **`/etc/caddy/import/stacks`**, which matches **`import ... stacks/*/caddy_snippet.conf`**). Reload after edits, e.g. from the caddy stack dir: **`docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile`**.

## Caddy path layout (this stack's snippet)

| Public URL | Upstream |
|------------|----------|
| `https://<host>/` and `https://<host>/ui` | Dashboard. Both paths are rewritten to upstream `/ui/` with the original query string, including on return from sign-in. Swagger stays under `/api/…`. |
| `https://<host>/api/v1/...` | OpenAI-compatible API (prefix stripped) |
| `https://<host>/api/docs`, `/api/openapi.json`, `/api/health/liveliness`, … | Same as upstream root paths after stripping `/api` |
| Old `https://<host>/v1/...` | **308** to `/api/v1/...` |
| `https://<host>/litellm/...` | Pass-through (CEL: path is **`/litellm`** or starts with **`/litellm/`**, avoids Caddy **`/litellm/*`** one-segment-only matching) |
| `https://<host>/.well-known/litellm-ui-config` | Optional pass-through (same JSON as under **`/litellm/`**) |
| `https://<host>/ui/*/favicon.ico` and **`/ui/*/*/favicon.ico`** | **Rewrite** → **`/ui/favicon.ico`** (two `handle` lines; deeper paths need another rule or upstream fix) |
| `https://<host>/ui/login`, **`/ui/v2/login`**, … (**POST**) | **`uri strip_prefix /ui`** → upstream **`/login`** or **`/v2/login`** (POST to `/ui/v2/...` alone upstream returns **405**) |
| `https://<host>/login`, **`/v2/login`**, … (**POST**) | Pass-through (not rewritten to **`/ui/...`**) |
| `https://<host>/management/v1/users/me` | Pass-through for the dashboard's authenticated session lookup. |
| `https://<host>/gateway/daily/activity`, `/telemetry/settings`, and `/telemetry/ui_events/enabled` (**GET**) | Pass-through for gateway Usage data and the Telemetry settings page. |
| **`/get/*`**, **`/get_image`**, **`/organization/*`**, **`/project/*`**, **`/sso/*`**, **`/policy/*`**, **`/policies/*`**, **`/prompts/*`**, **`/guardrails/*`**, **`/callbacks/*`**, **`/config/*`**, **`/config_overrides/*`**, **`/credential*`**, **`/credentials*`**, **`/customer*`**, **`/end_user*`**, **`/end_users*`**, **`/budget*`**, **`/cache*`**, **`/global*`**, **`/router*`**, **`/cloudzero*`**, **`/alerting*`**, **`/email*`**, **`/claude-code*`**, **`/schedule/*`**, **`/search_tools/*`**, **`/tag/*`**, **`/vector_store/*`**, **`/in_product_nudges`**, **`/v2/*`**, **`/callback`** (OAuth) | Admin UI & proxy management APIs (pass-through via a CEL prefix matcher; the default SPA rule would otherwise prefix **`/ui`** and cause **404**/**405**). Do not use legacy **`path /callback*`**, it matches **`/callbacks`**. |

**Docker-only clients** (same Docker network as `litellm`) should keep **`http://litellm:4000/v1`**, no `/api` prefix (traffic does not go through this Caddy layout).

## Integration

| Client | Setting |
|--------|---------|
| **Open WebUI** | Through Caddy: API base **`https://<host>/api/v1`** (not `/v1` at host root). On **`ai-backend`**: **`http://litellm:4000/v1`**. API key = `LITELLM_MASTER_KEY` or a LiteLLM virtual key. |
| **LibreChat / n8n** | Any field expecting an OpenAI-compatible base URL + API key |
| **Ollama** | Keep `http://ollama:11434` for direct pulls; LiteLLM adds routing, keys, and extra backends |
| **Infinity** | [CPU reranking](../infinity/README.md) on `ai-backend`. Clients use LiteLLM's authenticated `POST /v1/rerank`. |
| **Whisper ASR** | [OpenAI-compatible adapter](../whisper-asr/README.md#integration) on `ai-backend`. Clients use authenticated `POST /v1/audio/transcriptions`. |
| **Kokoro** | [Speech synthesis](../kokoro-tts/README.md#integration) on `ai-backend`. Clients use authenticated `POST /v1/audio/speech`. |
| **SearXNG** | Register `searxng-web` using provider `searxng`, base URL `http://searxng:8080`, and zero cost per query. Enable JSON search in SearXNG. The optional result limit below applies to authenticated `POST /v1/search/searxng-web`. |

When using GitHub Copilot models with Vane or other clients that depend on system
instructions, set `litellm_settings.disable_copilot_system_to_assistant: true` in
the proxy YAML. Some LiteLLM versions otherwise rewrite system messages as
assistant messages, which breaks Vane's JSON classifier output. The example
includes this setting. Preparation preserves existing configurations, so add the
setting explicitly after a verified configuration and database backup, then
restart the same proxy image and check structured output plus streaming.

## SearXNG result limit

If your LiteLLM version returns a full results page for SearXNG, include
`docker-compose.searxng.yml` alongside the base Compose file. Append
`searxng_result_limit.handler` to `litellm_settings.callbacks` in the private
proxy YAML, then redeploy. The callback preserves the provider's order and
returns at most `max_results` results for `searxng-web`. It defaults to ten
when the client omits the limit.

## Local routing, retries, and access groups

Use local chat deployments for every tier of a local auto-router. Set its
default to a local deployment as well. Preview simple and reasoning prompts
before publishing the alias, then check live completions and the selected
deployment. If clients use scoped keys, verify that the key can call the
alias and its eligible tier targets. [LiteLLM auto-routing](https://docs.litellm.ai/docs/proxy/auto_routing)

Use `router_settings.model_group_retry_policy` for chat deployments that
should retry transient backend errors. One retry for internal or unavailable
errors is sufficient for the local Ollama chat tiers. Skip timeout retries
on a single Ollama backend to avoid repeating a long generation. Set
`litellm_params.num_retries: 0` on local speech, reranking, and Decision
deployments that should return the first error. [LiteLLM retry policies](https://docs.litellm.ai/docs/router/learn/reliability)

Group models by what a client needs. Give a reranking app only the local
reranking group and restrict its key to `/v1/rerank`. When switching an
existing key to a group, test a permitted request and a denied request
and verify that its budget and allowed routes are preserved.
[LiteLLM access groups](https://docs.litellm.ai/docs/proxy/access_groups)

Set `litellm_params.num_ctx` on Ollama chat deployments to an explicit
runtime context size. Keep `model_info.max_input_tokens` within that
window with room for generation. Verify the effective context in
`ollama ps` after a request through LiteLLM.

### Optional gateway metrics

Append `prometheus` to `litellm_settings.callbacks` and enable
`litellm_settings.require_auth_for_metrics_endpoint`. Use a dedicated
virtual key limited to `/metrics` and `/metrics/`, and keep it in
Infisical as `LITELLM_PROMETHEUS_API_KEY`. Include
`docker-compose.metrics.yml` on the private scrape network. See the
[Prometheus setup](../prometheus/README.md#optional-litellm-metrics) and
[Grafana dashboard](../grafana/README.md#litellm-gateway).

When using GitHub Copilot models with Vane or other clients that depend on system
instructions, set `litellm_settings.disable_copilot_system_to_assistant: true` in
the proxy YAML. Some LiteLLM versions otherwise rewrite system messages as
assistant messages, which breaks Vane's JSON classifier output. The example
includes this setting. Preparation preserves existing configurations, so add the
setting explicitly after a verified configuration and database backup, then
restart the same proxy image and check structured output plus streaming.

For partial changes to database-backed models, use
`PATCH /model/{model_id}/update`. In LiteLLM 1.103.2, the legacy
`POST /model/update` endpoint can discard omitted extra parameters, including
provider-required `extra_headers`. Back up and verify an isolated restore before
editing models, then verify the complete provider configuration and a synthetic
request after restarting the same proxy image.

## Portainer

For updates and redeploys, follow [AI settings persistence](../../documents/AI-SETTINGS-PERSISTENCE.md).
Retain the private YAML, PostgreSQL volume, scoped keys, provider controls and
the complete private override selection. Copilot authentication also needs its
configured token-directory mount. Save `COMPOSE_FILE` in `stack.env` so preparation
preserves the selection when it refreshes `.env`.

- Repository compose path: `stacks/litellm/docker-compose.yml`.
- Run `./prepare-stack.sh` on the host so `~/.config/litellm/config.yaml` and `stack.env` exist (or paste their contents / bind-mount paths in Portainer).
- Attach the app to **`ai-backend`** and **`ingress-public`**; PostgreSQL stays private.

## Health

- In-container: `GET http://127.0.0.1:4000/health/liveliness` (upstream spelling)
- Through this Caddy snippet: **`GET https://<host>/api/health/liveliness`**

## Notes

- **Model names and metadata:** Use the Ollama tag or the provider and model name for the visible deployment. For existing clients, map former names to the new deployment via `router_settings.model_group_alias` with `hidden: true`, and migrate scoped model grants to the canonical name. Verify that each model appears once in discovery and that a scoped key can still call its old name. Record supported endpoints, verified input and output limits or embedding dimensions where applicable, and provider pricing. Use the installed Ollama model's metadata and configured context caps for local routes. Router-dependent limits and unsupported fields can be left blank.
- **Local model pricing:** set both `input_cost_per_token` and `output_cost_per_token` to `0` under `litellm_params` for self-hosted Ollama routes. Explicit zeros let LiteLLM serve those routes after a key reaches its spend limit. Use request and token counts for local usage. [LiteLLM budget behavior](https://docs.litellm.ai/docs/proxy/users)
- **CSP report-only + `/cdn-cgi/challenge-platform`:** if the console reports violations against **`script-src 'unsafe-inline' 'unsafe-eval'`** or **`connect-src 'none'`** for Cloudflare's **`…/cdn-cgi/challenge-platform/…`** scripts, that is almost always **Cloudflare bot / challenge scripts** colliding with a **Content-Security-Policy-Report-Only** policy (from Cloudflare **Transform / Security Headers** or similar). **Report-only does not block anything**, it only logs. To reduce noise: relax or remove that report-only CSP for this hostname, lower **Security Level** / bot sensitivity for **`litellm.example.com`**, or accept the messages. This stack's **Caddy snippet does not set that CSP**; fixing it is in **Cloudflare** (or whatever adds the header), not in the proxy routes here.
- **Browser console noise:** messages from **`console-log.service.ts`**, **`runtime.lastError`**, **`Failed to set badge state`**, or **`bitwarden_*`** / **`bootstrap-autofill-overlay.js`** are almost always **password-manager extensions** (e.g. Bitwarden), not LiteLLM. Use a private window or disable the extension on this site to confirm.
- **Postgres** ships with this stack (`litellm-postgres`, volume **`litellm_pg18data`**). Set **`POSTGRES_PASSWORD`** in **`stack.env`**; **`DATABASE_URL`** is built in **`docker-compose.yml`**. **External DB:** remove the **`postgres`** service, remove the **`DATABASE_URL`** line under the **`litellm`** service **`environment:`** block, and set **`DATABASE_URL`** in **`stack.env`** yourself ([upstream deploy](https://docs.litellm.ai/docs/proxy/deploy#deploy-with-database)).
- Do not commit **`stack.env`** or secrets inside **`~/.config/litellm/config.yaml`**; use `os.environ/VAR` for keys.

## Updates

Verify the candidate digest against the signature and pinned signing key published in its [upstream release](https://github.com/BerriAI/litellm/releases/tag/v1.108.0). Stop proxy writers, back up configuration and PostgreSQL, and verify an isolated restore before allowing schema changes. Preserve service keys, model routes, provider settings, and UI authentication policy. After updating, verify existing key authorization, model listing, structured output, streaming, and database records. Restore the verified database with its original compatible proxy image if rollback is needed.

## Optional ChatGPT account proxy

The [openai-oauth stack](../openai-oauth/README.md) provides a dedicated account upstream. Add `-f docker-compose.oauth.yml` alongside the base Compose file only after preparing that stack. This adds a narrow network shared by the proxy and LiteLLM. Preserve existing providers and add only verified account models to the private configuration. Client services continue using their existing LiteLLM URL and authenticated keys. Back up the existing configuration and database before changing the live proxy, and preserve the current image rather than pulling a floating tag.

## Replace bootstrap UI credentials

Create a regular `proxy_admin` user with its own email and password through the authenticated `/user/new` API or Internal Users page. Verify that account can sign in before setting `general_settings.disable_env_credential_login: true` in the private proxy YAML and restarting the same proxy image. Verify the regular account again and confirm both environment-password and master-key UI sign-ins fail. API authentication with existing service keys must continue to work. Back up the configuration and PostgreSQL database and verify an isolated restore before this transition. Keep bootstrap credentials private for rollback, and never disable the fallback before a regular administrator is verified.
