# Navidrums

Browse configured HiFi and Qobuz providers and download music to a dedicated folder. Audio providers must be configured separately.

Upstream: [cesargomez89/navidrums](https://github.com/cesargomez89/navidrums). The image is pinned by digest.

## Preparation

Verify the media filesystem and create a dedicated existing directory. Set `NAVIDRUMS_DOWNLOADS_PATH` in `stack.env` to that directory, such as `/srv/media/downloads/navidrums`. Set PUID/PGID to its owner. Run `./prepare-stack.sh`, review `stack.env` and the private Caddy snippet, then rerun preparation after edits to synchronize the generated `.env` mirror. Preparation preserves existing files and never starts containers.

The service runs as the selected UID/GID. Its named volume must be writable by that UID before deployment. The upstream image initializes the default volume target for UID 1000. For other IDs, initialize only the application volume ownership before starting. Never recursively change ownership on media storage.

## Ingress and deployment

No host ports are published. Create the external `ingress-public` network and connect Caddy to it. Copy the ingress example and replace `192.0.2.10/32` with the actual tunnel connector IP. Attach an owner-only Cloudflare Access policy to `navidrums.example.com` and require connector JWT validation with that exact application audience. Route the hostname through the tunnel to `http://caddy:80`. Configure Access before enabling the origin route, then validate and reload Caddy. The snippet rejects direct TLS and local aliases. Recheck the connector IP after recreation, which otherwise fails closed.

Start with `docker compose up -d`. Verify the health check, owner browser access, anonymous Access challenge, direct-origin denial and writable `/downloads`. The native web gate is disabled because this configuration relies on Access. Do not expose the container port through another ingress.

## Providers and quality

The default requested quality is LOSSLESS. Configure and verify providers in the application before relying on downloads. Provider downtime, previews and unavailable recordings can still prevent a full lossless download. Do not infer file quality from its extension. No Spotify password or session is required by this example.

Keep any provider credentials in Infisical, in a dedicated `navidrums` project, `prod:/`. Native application credential caches are private app data and must never be committed. There are no required secret environment values in this example.

## Persistence and recovery

`navidrums_config` holds application settings and operational state. The dedicated bind mount holds downloads. Back up app data with the existing Restic workflow and verify an isolated restore before upgrades. Inventory media in place and preserve it independently. Never use `down -v` for routine maintenance. Restore compatible application data and the previous pinned image if an upgrade fails.

The container has CPU, memory and process limits, no devices or Docker socket, and no privileged mode. Only the web interface is enabled.
