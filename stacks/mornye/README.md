# Mornye

Web interface for Mornye, the SpotiFLAC successor. Resolves Spotify metadata and requests matching audio from configured providers.

Upstream: [mornyeapp/Mornye-Python](https://github.com/mornyeapp/Mornye-Python). The image is pinned by digest.

## Preparation

Verify the media filesystem and create a dedicated existing directory. Set `MORNYE_DOWNLOADS_PATH` in `stack.env` to that directory, such as `/srv/media/downloads/mornye`. Set PUID/PGID to its owner. Run `./prepare-stack.sh`, review `stack.env` and the private Caddy snippet, then rerun preparation after edits to synchronize the generated `.env` mirror. Preparation preserves existing files and never starts containers.

The service runs as the selected UID/GID. Its named volume must be writable by that UID before deployment. The upstream image initializes the default volume target for UID 1000. For other IDs, initialize only the application volume ownership before starting. Never recursively change ownership on media storage.

## Ingress and deployment

No host ports are published. Create the external `ingress-public` network and connect Caddy to it. Copy the ingress example and replace `192.0.2.10/32` with the actual tunnel connector IP. Attach an owner-only Cloudflare Access policy to `mornye.example.com` and require connector JWT validation with that exact application audience. Route the hostname through the tunnel to `http://caddy:80`. Configure Access before enabling the origin route, then validate and reload Caddy. The snippet rejects direct TLS and local aliases. Recheck the connector IP after recreation, which otherwise fails closed.

Start with `docker compose up -d`. Verify the health check, owner browser access, anonymous Access challenge, direct-origin denial and writable `/downloads`. The native web gate is disabled because this configuration relies on Access. Do not expose the container port through another ingress.

## Providers and quality

The default requested quality is LOSSLESS. Configure and verify providers in the application before relying on downloads. Provider downtime, previews and unavailable recordings can still prevent a full lossless download. Do not infer file quality from its extension. No Spotify password or session is required by this example.

Keep any provider credentials in Infisical, in a dedicated `mornye` project, `prod:/`. Native application credential caches are private app data and must never be committed. There are no required secret environment values in this example.

## Persistence and recovery

`mornye_config` holds application settings and operational state. The dedicated bind mount holds downloads. Back up app data with the existing Restic workflow and verify an isolated restore before upgrades. Inventory media in place and preserve it independently. Never use `down -v` for routine maintenance. Restore compatible application data and the previous pinned image if an upgrade fails.

The container has CPU, memory and process limits, no devices or Docker socket, and no privileged mode. Only the web interface is enabled.

The old ACRZeuss wrapper depends on a removed module repository. This stack deploys the maintained Mornye successor. Set `MORNYE_REGISTRIES` to explicitly reviewed registry JSON URLs. Empty means no audio providers. Registry extensions execute code, so review their source and checksums before installation. Persisted UI settings override environment defaults.

For a renamed installation, set `MORNYE_CONFIG_VOLUME` to the existing volume name before recreating the container. The default is `mornye_mornye_config`. The download directory is independent of the public hostname.

## Local music tools

The local image extends the pinned upstream image with Debian's `libchromaprint-tools`, providing `fpcalc`. Upstream already includes the shared library and Python bindings. The build generates disposable audio and verifies native fingerprint calculation and duplicate grouping. Run `docker compose build mornye` before deployment. `MORNYE_IMAGE` can select a published immutable custom image. The build context allowlist excludes runtime configuration.

To scan other music download folders, set the six optional source paths in `stack.env` and enable `COMPOSE_FILE=docker-compose.yml:docker-compose.music-downloads.yml`. Every source must already exist. Preparation checks paths when this override is enabled and preserves existing settings. Run preparation again after changing the environment, then recreate only Mornye.

In **Fix Local Files**, choose `/home/mornye/music-downloads` to see all seven sources, including Mornye's own downloads and the main library. The parent is inside the upstream approved home directory, so the browser picker and duplicate scanner can use it without widening application path validation. Additional music sources are read-only for scanning and duplicate review. Applying tags, moving files or removing duplicates from these mounts is intentionally unavailable. The original `/downloads` remains writable for Mornye's own downloads. The main library is mounted read-only using `MORNYE_LIBRARY_PATH`. Non-music download roots are excluded.

The pinned-source label patch names the Usenet source `usenet` and the library `main library` in the Network quick picks. It changes display labels only. Build tests verify these labels and preserve unrelated share names and all target paths.
