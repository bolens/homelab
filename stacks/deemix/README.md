# Deemix

Self-hosted Deezer downloader with a web interface, download queue, tags and artwork.

**Website:** https://github.com/bambanah/deemix
**Docs:** https://github.com/bambanah/deemix#readme
**GitHub:** https://github.com/bambanah/deemix
**Docker image:** https://github.com/bambanah/deemix/pkgs/container/deemix
**Releases:** https://github.com/bambanah/deemix/releases

## Setup and deployment

1. Copy `stack.env.example` to `stack.env`. Set `DEEMIX_DOWNLOADS_PATH` to a dedicated download directory and choose its owning `PUID`/`PGID`.
2. Verify the expected media filesystem is mounted before creating the directory. Preparation requires an existing path and Compose refuses to create missing bind sources.
3. Run `./prepare-stack.sh`. It preserves existing configuration and copies `stack.env` to the generated `.env` interpolation file. Repeat preparation after editing `stack.env`.
4. Create a self-hosted Cloudflare Access application for the exact public hostname. Attach only your owner policy, without a bypass or Everyone rule. Use the browser SSO form instead of a separate proxy password.
5. Route that hostname through the existing Cloudflare Tunnel to `http://caddy:80` on `edge-services`. Enable per-hostname `originRequest.access` with `required: true`, your team name, and this application's exact audience tag. Cloudflared must validate the Access JWT before forwarding to Caddy. See [origin parameters](https://developers.cloudflare.com/tunnel/reference/origin-parameters/#access-settings).
6. Replace the placeholder hostname and documentation-only connector IP in the private Caddy snippet. The HTTP origin accepts only the tunnel connector's exact address. Direct origin TLS and local aliases return 403. Recheck the connector IP after recreation and update the restriction if necessary. An address change fails closed. Do not remove the source restriction or rely on an unverified identity header.
7. Validate and gracefully reload Caddy. Start with `docker compose --env-file stack.env up -d`. Open your Access-protected hostname, then supply your own Deezer ARL through Settings. The ARL is session material stored natively in the private `/config` volume. If managed centrally, keep its canonical value in a dedicated Infisical project at `prod:/` and preserve the native consumer. Never put it in tracked examples, URLs or logs. Existing Caddy and tunnel credentials remain with their owning Infisical projects. This stack requires no secret environment variables.

Deemix uses a shared account session in single-user mode. Access must protect the entire hostname, including assets and WebSocket upgrades. Deezer account quality and availability determine downloads. Account login and a representative download must be checked by the owner. Deemix has no separate web-user login form.

## Persistence and runtime

| Item | Contract |
| --- | --- |
| Image | Upstream v4.8.0 pinned by immutable multi-platform digest |
| Internal port | 6595, HTTP and WebSocket through Caddy |
| Configuration | `deemix_config` named volume at `/config` |
| Downloads | Existing host directory at `/downloads` |
| Ownership | `PUID`/`PGID`, default 1000:1000; `UMASK_SET=022` |
| Media safety | Recursive download ownership repair is disabled |
| Resources | 2 CPUs, 1 GiB RAM, 256 PIDs |
| Health | HTTP GET `/` every 30 seconds |

No privileged mode, Docker socket, device or host networking is required. Initial image setup uses its normal root init process and drops the application to the configured account. Do not point `/downloads` at the music library or enable automatic overwrite/import without reviewing those settings.

## Infisical account session delivery

The pinned image supports native `/config/login.json` with an `arl` field. It does not read a `DEEMIX_ARL` environment variable. Keep `DEEMIX_ARL` as the canonical Infisical secret and render the native file, rather than adding an unused Compose environment variable.

Authenticate the Infisical CLI and create an owner-only output directory outside the checkout. Then stage a new candidate:

```bash
python3 stage-infisical-login.py --domain https://secrets.example.com \
  --project-id YOUR_PROJECT_ID --output /private/delivery/login.json
```

The helper requires exactly `DEEMIX_ARL` in `prod:/`, creates a mode-0600 native file, and refuses to overwrite an existing output. It never logs the token or changes the running app. Use `--profile` when needed. After a verified configuration backup, install the candidate at `/config/login.json`, owned by the configured `PUID:PGID` at mode 0600, and restart only Deemix. Verify account login and byte-for-byte read-back privately. Existing native login state is the offline restart cache. Failed manager fetches must preserve it. Coordinate later ARL replacements with the native consumer and remove disposable candidates after acceptance.

## Verification and recovery

Check container health and mounts, anonymous redirection to Access, direct-origin HTTP/TLS denial, owner-authenticated HTML/assets and WebSocket connectivity. Verify a temporary write through `/downloads`, remove the probe, then check configuration hashes survive recreation. A healthy interface does not prove account login or download success.

Before updates, record image, settings, queue and download inventory. Follow [backup and recovery](../../documents/BACKUP-AND-RECOVERY.md): back up the configuration volume, private snippet, Access/tunnel configuration and delivery state through existing Restic, restore them in isolation and verify bytes before proceeding. Downloads are media and must stay outside app-data backups. Verify them in place. Restore the prior compatible image and verified configuration if preservation fails. Rollback of a new installation removes only its route/container, retaining configuration and downloaded files.

If ingress fails, check the Caddy network, upstream port, tunnel Host routing, connector address, Access policy and JWT audience. If writes fail, check the real media mount and UID/GID permissions. Do not recreate a missing remote mount as a local directory.

A new public hostname can remain negatively cached by a recursive resolver after its DNS record exists. The HTML/API may load through a browser proxy while the browser's direct WebSocket lookup fails, producing “Couldn't connect to local server.” Compare the system resolver and the configured recursive resolver with authoritative/public answers. Wait for the negative TTL to expire, clear local caches, and reload the actual affected tab. Verify again with normal DNS after removing any temporary exact-host resolver route; a successful test under that workaround does not establish normal-path recovery. Avoid leaving unrelated DNS settings changed.
