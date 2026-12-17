# nodepad

Spatial, AI-augmented thinking canvas ([nodepad](https://github.com/mskayyali/nodepad)), notes on a canvas with automatic classification and connections. Direct-provider API keys stay in browser settings. The optional LiteLLM provider uses a server-held, model-restricted key and requires owner-only access to the entire site. Notes and provider selection remain in browser storage.

- **Homepage:** [nodepad.space](https://nodepad.space)
- **Repo:** [github.com/mskayyali/nodepad](https://github.com/mskayyali/nodepad)

## Published image (patch-engine)

The published `ghcr.io/bolens/homelab-nodepad` image is built by the private
patch-engine `nodepad` recipe (`local-ai` selection). The recipe pins the same
upstream commit as `clone-repo.sh` and carries all eight overlays below in order,
then builds, tests, scans and publishes a reviewed candidate:

```sh
patch-engine check nodepad --offline
patch-engine update nodepad
patch-engine verify nodepad
```

Patch-engine is self-contained, so no separate retained checkout or worktree of
this repository is needed as a Nodepad build context. When a patch here changes,
update the recipe's overlays to match. The `clone-repo.sh` flow below remains for
local builds and patch refreshes.

## Homelab patches (`patches/*.patch`)

Upstream sources live in `./repo` (gitignored). **`clone-repo.sh`** fetches
the pinned [mskayyali/nodepad](https://github.com/mskayyali/nodepad) revision,
resets the tree to that clean checkout, then applies **`patches/*.patch` in
sorted order** so overlays survive deliberate upstream updates.

- **`docker compose build`** copies `./repo` as-is; it must already be patched. Run **`./clone-repo.sh` before every build** (or after editing patches) so `repo/` matches upstream + `patches/*.patch`. Patches are not re-applied inside the Dockerfile (that would double-apply when `repo/` is already patched).
- If a patch **fails** after updating `UPSTREAM_REVISION` in `clone-repo.sh`,
  upstream changed overlapping lines. Refresh the affected patch(es): apply
  `0001…000N-1` in order, commit a baseline (`git commit -am baseline`), make
  edits, then save the resulting patch and restore the pinned checkout.
- **`./verify-patches.sh`**, runs `clone-repo.sh` then `npm ci` + `npm run build` in `./repo` (optional CI check).

Current patches (apply in lexical order; do not rename):

| Patch | Purpose |
|-------|---------|
| `0001-homelab-ollama-proxy.patch` | Ollama provider + `/api/ollama/...` proxy to `OLLAMA_ORIGIN`. |
| `0002-homelab-umami-and-metadata.patch` | Self-hosted Umami (`UMAMI_*` env), CSP from script URL, `generateMetadata` + `NODEPAD_SITE_URL`. |
| `0003-homelab-ux-selfhost.patch` | Build-time default provider/model, OpenRouter `Referer` = current origin, About + banner copy for homelab. |
| `0004-homelab-ops-health-and-proxy-guard.patch` | `GET /api/health`, optional `NODEPAD_ALLOWED_ORIGINS` on mutating Ollama proxy calls. |
| `0005-homelab-fetch-url-useragent-ollama-patch-health-head.patch` | `/api/fetch-url` User-Agent uses `NODEPAD_SITE_URL` origin; `PATCH` on `/api/ollama` proxy; `HEAD /api/health` for probes. |
| `0006-homelab-fetch-url-redirect-ssrf-guard.patch` | After `redirect: "follow"`, reject the **final** response URL if it matches the same blocked-host rules as the initial URL (redirect SSRF bypass). |
| `0007-next-standalone-output.patch` | Standalone Next.js output for the maintained container. |
| `0008-homelab-litellm-provider.patch` | Selectable LiteLLM provider with a bounded same-origin server proxy. |

## Environment (stack / build)

| Variable | Where | Purpose |
|----------|--------|---------|
| `OLLAMA_ORIGIN` | runtime | Ollama base URL inside Docker (default `http://ollama:11434`). |
| `NODEPAD_SITE_URL` | runtime | Public site URL for metadata / OpenGraph (e.g. `https://nodepad.example.com`). |
| `UMAMI_SCRIPT_URL` | runtime | Full URL to your Umami `script.js` (omit to disable analytics). |
| `UMAMI_WEBSITE_ID` | runtime | Umami website id (required with `UMAMI_SCRIPT_URL`). |
| `NODEPAD_ALLOWED_ORIGINS` | runtime | Exact allowed origins, comma-separated. Required for LiteLLM mutations unless `NODEPAD_SITE_URL` supplies the origin. Ollama keeps its existing optional guard. |
| `LITELLM_BASE_URL` | runtime | Gateway API base, default `http://litellm:4000/v1`. |
| `LITELLM_API_KEY` | runtime secret | Model-restricted inference key. Never use a gateway master key or a `NEXT_PUBLIC_*` variable. |
| `LITELLM_ALLOWED_MODELS` | runtime | Comma-separated model aliases, default `gemini-flash-lite,copilot-sonnet,copilot-gemini`. |
| `NEXT_PUBLIC_HOMELAB_DEFAULT_PROVIDER` | **build** arg (optional) | e.g. `ollama`, first-visit default in the client bundle. Not read from `stack.env` at build unless you pass it explicitly (see below). |
| `NEXT_PUBLIC_HOMELAB_DEFAULT_OLLAMA_MODEL` | **build** arg (optional) | e.g. `llama3.2` when default provider is Ollama. Same as above. |

**Runtime:** Put `OLLAMA_ORIGIN`, `NODEPAD_SITE_URL`, `UMAMI_*`, `NODEPAD_ALLOWED_ORIGINS` in **`stack.env`**. `docker-compose.yml` loads them with **`env_file: stack.env`** only, Compose does **not** need a project `.env` or symlink for those variables.

**Optional `NEXT_PUBLIC_*` (baked into the JS bundle):** Compose does **not** read `env_file` during `docker compose build`. Pass **`docker compose build --build-arg NEXT_PUBLIC_HOMELAB_DEFAULT_PROVIDER=ollama --build-arg NEXT_PUBLIC_HOMELAB_DEFAULT_OLLAMA_MODEL=llama3.2`** (see Dockerfile `ARG` lines), or add your own `build.args` + project env file if you prefer interpolation-driven builds.

## Ollama (local models)

1. Run the **Ollama** stack on **`ai-backend`** so `http://ollama:11434` resolves from Nodepad.
2. Rebuild/restart nodepad after changing patches or compose.
3. In the app: **☰ → Settings → Provider → Ollama (local)**. Set **Model** to a pulled tag (e.g. `llama3.2`). API key is optional (Ollama ignores it unless you enable auth upstream).

## LiteLLM (optional Google and Copilot models)

Protect the entire hostname, including `/api/litellm`, with an owner-only ingress
policy before setting the server key. Nodepad has no built-in account authentication.
An origin check does not replace access control. The provided Caddy snippet needs
an external authentication policy or equivalent trusted-network restriction.

1. Run LiteLLM on `ai-backend` and configure the desired upstream providers there.
2. Create a model-restricted inference key for the aliases in `LITELLM_ALLOWED_MODELS`.
3. Set `LITELLM_API_KEY` and your exact `NODEPAD_ALLOWED_ORIGINS` or
   `NODEPAD_SITE_URL` in private `stack.env`. Keep the key outside Git and backups
   shared with other users. Recreate Nodepad to load runtime changes.
4. In Settings, select **LiteLLM** and a model. No browser API key is needed.
   Existing browser settings and first-visit defaults remain unchanged.

The proxy permits model discovery and chat completions only. It filters discovery
against the configured aliases, rejects browser-supplied upstream settings, limits
requests to 1 MiB and 64 messages, caps output at 8192 tokens, and times upstream
requests out after 60 seconds. It does not store prompts. Copilot Gemini and the
optional `openrouter-free` alias use a 1200-token synthesis budget because reasoning
counts toward their output limit. Other synthesis budgets stay unchanged.
Cloud model selection
sends the selected note content through LiteLLM to that provider.

Run `./verify-litellm.sh` after preparing source and installing its dependencies.
Keep a private copy of `stack.env` and the previous image before deployment.
There is no server-side note database to migrate. Verify saved browser settings
still select their prior provider, then select LiteLLM explicitly for a synthetic
request. Restore the previous image and private configuration if verification fails.

## Quick start

### Local (`docker compose`)

1. From this directory:

   ```bash
   ./prepare-stack.sh
   ./clone-repo.sh
   ./verify-patches.sh   # optional: confirms patches + npm build
   docker compose build   # add --build-arg for NEXT_PUBLIC_* if needed
   docker compose up -d
   ```

2. Point Caddy at this stack: ensure `stacks/caddy/` imports `stacks/*/caddy_snippet.conf`, copy `caddy_snippet.conf.example` → `caddy_snippet.conf` (done by `prepare-stack.sh`), set your real hostname, reload Caddy.

3. Open `https://nodepad.example.com` (replace with your hostname). In the app: menu → **Settings** → choose provider → API key and/or **Ollama** model (settings stay in browser `localStorage`; Ollama traffic is proxied through this app to `OLLAMA_ORIGIN`).

Until a registry (for example Harbor) is reachable, **this path is the simplest**, compose builds and tags **`nodepad:latest`** by default.

### Portainer

1. **Image:** Use `ghcr.io/bolens/homelab-nodepad:latest` or a commit tag from [custom-image CI](../../documents/CUSTOM-IMAGES.md). Remove the `build:` block and set `image:` to that tag in your Portainer stack definition. That image comes from the patch-engine `nodepad` recipe (see [Published image](#published-image-patch-engine)). To build your own image instead, run `./clone-repo.sh`, then build and push it to your registry. The upstream `repo/` checkout is gitignored and must be prepared before a local build.
2. **Networks:** Ensure external **`ai-backend`** and **`ingress-public`** exist.
3. **Stack:** In Portainer → **Stacks** → **Add stack** → use **Repository** (recommended) with this monorepo's URL and **Compose path** `stacks/nodepad/docker-compose.yml`, or paste the contents of that file in the web editor.
4. **Environment:** Paste the same variables as `stack.env.example` into Portainer's stack environment (or attach an env file). Runtime keys match **`env_file`** usage in compose.
5. **Caddy:** Add or enable the snippet from `caddy_snippet.conf.example` (via `prepare-stack.sh` or manual copy) on your Caddy host and reload Caddy.

## Networking

- **Internal AI/Caddy:** `http://nodepad:3000` on `ai-backend` and `ingress-public`.
- **No host ports**, use Caddy only.

## Updating

Preserve the complete ordered `COMPOSE_FILE` selection in private `stack.env`,
including provider and maintenance overrides, then re-run preparation to refresh
`.env`. Keep the existing `NEXT_PUBLIC_*` build arguments when rebuilding so
first-visit defaults survive. Browser-owned settings and notes require the same
site origin. See [AI settings persistence](../../documents/AI-SETTINGS-PERSISTENCE.md).

**Local:**

```bash
./clone-repo.sh
docker compose build --no-cache
docker compose up -d
```

**Registry / Portainer:** Rebuild and push a new tag (or `:latest`), update **`image:`** (or the Portainer image field) if the tag changed, then **Pull and redeploy** the stack in Portainer.

**Changing `stack.env` locally:** Edit `stack.env`, then `docker compose up -d` (or `--force-recreate`) so the container picks up runtime vars. Rebuild only when you change **`NEXT_PUBLIC_*`**, patches, or the image build itself.

## Resources

Builds can use significant RAM during `next build`; allow ~2–4 GiB free on the Docker host for the build step. Runtime is modest (~512 MiB–1 GiB).

The proxy classifies complete bounded SSE events before forwarding them. Provider
error events and successful-status JSON error envelopes return generic errors;
normal model content remains unchanged. `make nodepad-source-check` runs the
focused proxy, client and TypeScript controls against the prepared pinned source.
The image build and `make ci-local` run the same controls.
