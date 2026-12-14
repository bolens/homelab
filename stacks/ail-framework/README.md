# AIL framework

The locally built AIL 7 image includes a dark interface theme. The final build
stage appends `ail-dark-mode.css` to AIL's shared Bootstrap stylesheet so the
theme covers the login, settings, dashboard, table, form, and modal templates
without maintaining forks of upstream HTML. It also appends
`ail-dark-mode.js` to ECharts so canvas-rendered charts use the bundled dark
theme.

**AIL** (Analysis Information Leak framework) analyses potential information leaks from unstructured data: pastes (Pastebin-style), streams, and crawled content. It detects credentials, credit cards, API keys, PGP data, and more; supports trackers (YARA, regex, terms), correlation, MISP/TheHive export, and optional Tor hidden-service crawling.

**Website:** https://www.ail-project.org
**Docs:** https://github.com/ail-project/ail-framework/tree/master/doc
**GitHub:** https://github.com/ail-project/ail-framework
**Releases:** https://github.com/ail-project/ail-framework/releases

## Quick start

1. **Environment** – Copy `stack.env.example` to `stack.env` if you want to set `TZ` (optional), then run `docker compose --env-file stack.env up -d` or set the same vars in the Portainer stack Environment.
2. **Deploy:** `docker compose --env-file stack.env up -d` (or add the stack in Portainer).
3. **Access:** Open via Caddy (e.g. https://ail.home or https://ail.example.com). **Default login:** email `admin@admin.test`. (Some images may write the generated password to a file in the container; if that doesn't work, run **Reset password** below.) Change the password after first login.
4. **Reset admin password (recommended):**
   `docker exec ail-framework bin/LAUNCH.sh -rp`
   (If the container name or path differs, adjust accordingly.)
   Then read the new password: `docker exec ail-framework cat /opt/AIL/DEFAULT_PASSWORD`
   This resets **`admin@admin.test`** (creates it if missing, or sets a new password if it already exists). It also writes a **new API key** for that user. If you had renamed the admin email, log in as **`admin@admin.test`** with the new password, then clean up duplicate users in the UI if needed.

### Login lockout ("Please wait …s") and recovery

- **Stock image:** after **5** failed attempts per IP or per username, AIL blocks further tries for **300 seconds** (Redis_Cache, port **6379**).
- **This stack:** uses the upstream lockout behavior; no application source files are bind-mounted.
- **Clear lockout without waiting:** from this directory, `./clear-login-lockout.sh` (or `bash clear-login-lockout.sh`).
- **Username is your email** (case-sensitive in this image). After changing the admin email, use the **new** address to sign in, not `admin@admin.test`, unless you ran **`-rp`**, which resets **`admin@admin.test`** again.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse proxy to `ail:7000`). The AIL UI serves HTTPS with a self-signed cert; Caddy is configured with `tls_insecure_skip_verify` for the backend. |
| **Networks** | `security-research` for trusted research peers; `ingress-admin` for Caddy. |
| **Image** | Default: CPU-only `ail-framework:7.0`. Override with `AIL_IMAGE`, or use `docker-compose.gpu.yml` for `ail-framework:7.0-gpu`. |
| **Storage** | Named volumes for PASTES, CRAWLED_SCREENSHOT, DATA_KVROCKS, indexdir, HASHS, logs. |
| **Crawlers** | Lacus 1.25.1 provides Playwright/Chromium captures; a separate Tor service provides `.onion` SOCKS routing. AIL starts its Crawler and CrawlerImporter workers with a two-capture limit. |
| **Login behavior** | Uses upstream AIL 7.0 behavior; the old 5.x `root.py` override is no longer mounted. |
| **GPU** | Disabled by default. Add `-f docker-compose.gpu.yml` to use the CUDA image and expose the host NVIDIA GPU. |
| **Flask bind** | The final build stage changes AIL's loopback-only default to `0.0.0.0:7000` so Caddy can reach the container over `ingress-admin`. |

## Resources

AIL is resource-intensive and typically needs **>6GB RAM**. The default CPU image omits
the several-GB CUDA/NVIDIA/Triton runtime. The optional GPU image retains it for
accelerated OCR.

The runtime image defaults OpenBLAS, OpenMP, MKL and NumExpr to one thread per
worker. AIL starts many worker processes; unrestricted numerical thread pools can
exhaust the container's process limit during startup. Operators can override the
corresponding `*_NUM_THREADS` environment variables when sizing larger deployments.

## Using AIL 7.x (official build)

Official releases (e.g. **v7.0**) are not published as images; this stack builds from the [official repo](https://github.com/ail-project/ail-framework). The official image and this compose file use **/opt/AIL** for data paths.

`Dockerfile.build` consumes an externally prepared, ignored source directory at
`ail-framework-docker/ail-framework`. Prepare a new context from AIL **v7.0**
([commit `416cff1`](https://github.com/ail-project/ail-framework/tree/416cff17724ce1787c9b5b19a9c771651fdcdeb5)).
Its operator-maintained Jammy fixes must implement the existing
`AIL_INSTALL_PHASE=native` / `python` and `AIL_TORCH_VARIANT` installer contracts,
plus the Python 3 installer adaptations. This repository does not supply those
local patches or the source directory. An unmodified upstream checkout does not
implement the split installer contracts; prepare and review them separately,
preserving an existing context's unrelated patches and configuration.

Keep `bin/LAUNCH.sh` identical to that pinned upstream revision through both
installer phases. `pystemon-runtime.json` records its complete SHA-256 and source
URL. The private runtime installer refuses a changed launcher before updating
only the collector command. Review any existing launcher customization separately
instead of bypassing that guard. The tracked image's removal of launch-time
self-update happens afterward, in the final image stage.

The native builder stays on Ubuntu 22.04 because its cleanup and runtime packages
use Python 3.10 and Jammy library names. Upgrading the Ubuntu release requires
updating those paths, package names, and Python dependency locks together, then
verifying the complete CPU image build and native application startup. Dependabot
refreshes the selected Ubuntu release digest; release changes require that
reviewed migration. The custom
image CI builds Lacus and Tor; it does not build the AIL application image. Installed Python package test directories are retained because QReader imports NumPy testing helpers during normal startup.

Pystemon alone uses a private CPython 3.13.18 runtime under
`/opt/pystemon-runtime`. Its SoupSieve 4.0.1 lock requires Python 3.11.5 or newer;
AIL's main environment and `PystemonImporter.py` remain on the existing Python
3.10 ABI. The build verifies every Python file in the pinned Pystemon source and
the complete upstream launcher before changing only the collector command.
The collector retains AILENV's Redis 5-compatible client, `redis==5.3.1`, and
its locked PyJWT dependency. The qualification exercises the pinned storage's
actual PING and LPUSH calls against a disposable Redis 5 RESP2 wire fixture,
including rejection of a forced RESP3 client and the former Redis 8.1 default.
The [fixed Redis 8.1 negative supplier](../../scripts/ci/fixtures/pystemon-redis8-negative.txt)
is test data outside the production pip update directories. Keep that version
fixed to preserve the regression. These fixtures do not qualify a real Redis
server or configured collection.
`pystemon-runtime.json` owns the immutable Python archives and source hashes.
Review this manifest manually when updating the standalone interpreter or either
upstream source; Dependabot continues to monitor the package lock and Ubuntu image.

Run `make ail-pystemon-check` for the same installer, repeat-install integrity,
compiled dependency imports, guarded launcher arguments and non-starting
entrypoint controls used by the `ail-pystemon-controls` Woodpecker step. That
step executes on the pinned Ubuntu 22.04 image on amd64. The arm64 supplier has a
verified upstream checksum but no executed qualification lane. These focused
checks do not qualify the full CPU/GPU image build or application startup.

1. **Build both variants.** Native compilation is shared by BuildKit; build the
   CPU image first so the primary image does not wait for CUDA downloads:
   ```bash
   cd stacks/ail-framework
   docker build -f Dockerfile.build \
     --build-arg AIL_TORCH_VARIANT=cpu \
     -t ail-framework:7.0 .
   docker tag ail-framework:7.0 ail-framework:7.0-cpu
   docker build -f Dockerfile.build \
     --build-arg AIL_TORCH_VARIANT=gpu \
     -t ail-framework:7.0-gpu .
   ```
   The retained release tags are `7.0` (CPU default), `7.0-cpu`, and
   `7.0-gpu`. Each build includes the runtime dependency and interface patches
   in its final stage; no separately tagged intermediate image is required.

2. **Optional GPU deployment:**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
   ```
   This uses `ail-framework:7.0-gpu`; set `AIL_GPU_IMAGE` to override it.

3. **Default CPU deployment:** `docker compose --env-file stack.env up -d`.

### Pushing the AIL 7.x image to Harbor

AIL 7.x images are **large** (often **many GB** compressed). A public Harbor hostname fronted by Cloudflare is often limited to ~**100 MB** upload per request, so **push and pull via `harbor.local`** (direct to Harbor on your LAN) for this image.

1. **Check image size** (optional):
   ```bash
   docker image inspect ail-framework:7.0 --format '{{.Size}}' | awk '{print $1/1024/1024/1024 " GB"}'
   ```

2. **Log in** to the registry you will use:
   ```bash
   docker login harbor.local
   ```

3. **Tag and push** (replace `PROJECT` with your Harbor project, e.g. `homelab`):
   ```bash
   for TAG in 7.0 7.0-cpu 7.0-gpu; do
     docker tag "ail-framework:${TAG}" "harbor.local/PROJECT/ail-framework:${TAG}"
     docker push "harbor.local/PROJECT/ail-framework:${TAG}"
     docker image rm "harbor.local/PROJECT/ail-framework:${TAG}"
   done
   ```
   `7.0` and `7.0-cpu` intentionally reference the same CPU image.

4. **Use on other hosts:** Set `AIL_IMAGE=harbor.local/PROJECT/ail-framework:7.0` in `stack.env`, keep `docker-compose.override.yml` (same `/opt/AIL` paths). Ensure Docker trusts Harbor's TLS cert where needed (see e.g. [social-hunt README](../social-hunt/README.md) → "harbor.local: certificate signed by unknown authority" if applicable).

## Caddy reverse proxy

The stack uses `security-research` for research-tool communication and `ingress-admin` so Caddy can reach `ail:7000`. The AIL Flask app uses HTTPS with a self-signed certificate; the Caddyfile uses:

- `reverse_proxy https://ail:7000` with `transport http { tls_insecure_skip_verify }`.
- **`header_up Host {host}`** and **`X-Forwarded-Host`** so Flask sees your public hostname (not `ail:7000`). Without this, login and `?next=` redirects can loop or send the browser to the wrong host.
- **`header_up X-Forwarded-Proto {scheme}`** so the client scheme (https/http) matches the site block.

### Login problems (after restarts or unrelated to Docker changes)

- **Not caused by** the compose `tmpfs` for `/run/screen` or screen restarts: user accounts live in Kvrocks/Redis volumes.
- **Redirect loop or "can't log in" via Caddy:** ensure your live Caddyfile includes the **`Host` / `X-Forwarded-*`** lines from `caddy_snippet.conf.example`, then reload Caddy. Clear site cookies for your AIL hostname and try again.
- **Wrong or unknown password / lost access after API key change:** `docker exec ail-framework bin/LAUNCH.sh -rp`, then `docker exec ail-framework cat /opt/AIL/DEFAULT_PASSWORD`. Sign in as **`admin@admin.test`**; create a new API key under settings after you are in.
- **Brute-force timer:** run `./clear-login-lockout.sh` from this stack directory (or wait for TTL).
- Flask also picks a **new random `SECRET_KEY` and session cookie name on each process start**, so expect to sign in again after container restarts; that is upstream AIL behavior, not the stack tmpfs change.

## Crawlers

The default compose deployment includes:

- `ail-lacus`, pinned to Lacus 1.25.1 with Chromium, for clear-web captures.
- `ail-tor`, an internal SOCKS5 proxy used automatically for `.onion` captures.
- AIL's `Crawler` and `CrawlerImporter` workers, enabled at container startup.

AIL stores the Lacus endpoint in its Kvrocks volume. For a new deployment, set it
once under **Crawlers → Settings** to `http://lacus:7100`, or run:

```bash
docker exec -w /opt/AIL/bin ail-framework /opt/AIL/AILENV/bin/python -c \
  'from lib import crawlers; crawlers.save_lacus_url_api("http://lacus:7100", None)'
```

Lacus uses Ubuntu's `python3-poetry` package. Supervisor starts both workers
through `/usr/bin/poetry`; a user-local Poetry path prevents the website and
capture manager from starting. Rebuild the Lacus image after changing its
supervisor configuration.

The crawler services are internal-only. `only_global_lookups` prevents Lacus
from being used to scan private addresses. I2P and interactive headed captures
remain disabled because this stack does not include an I2P router or Tactus/xpra
sidecar.

## Start

From this directory: `docker compose up -d`.
In Portainer: Stacks → Add stack → paste the compose, deploy.

## Companion image maintenance

The Lacus build pins 1.28.1 and its matching Playwright dependencies. Keep the
Valkey source on the 8.0 release line, currently 8.0.12. Rebuild and verify the
capture manager, queue recovery and Tor/onion captures before deployment. The
Tor companion uses Alpine 3.24.4. These custom images require manual rebuilds.
