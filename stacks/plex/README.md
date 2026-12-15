# Plex

Self-hosted media server for movies, TV shows, and music. Plex serves your media library to web, mobile, TV apps, and other clients.

**Website:** https://www.plex.tv/  
**Docs:** https://support.plex.tv/  
**Docker image:** https://hub.docker.com/r/linuxserver/plex  
**Releases:** https://support.plex.tv/articles/205165398-plex-media-server-release-notes/  

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set:
     - `TZ` to your timezone.
     - `PUID` / `PGID` to the user/group that should own media and metadata.
     - Confirm media paths (defaults below `/mnt/unraid/media`).
     - Keep `PLEX_VERSION=latest` to install the newest release available to
       the signed-in account, or use `public` to avoid Plex Pass beta releases.
     - Optionally `PLEX_CLAIM` with a claim token from Plex (first run only).
2. **Deploy**
   - From this directory:
     ```bash
     docker compose --env-file stack.env up -d
     ```
3. **First run**
   - Browse to `http://<docker-host>:32400/web` and complete the Plex setup.
   - Add libraries pointing to:
     - `/data/tv` for TV shows.
     - `/data/movies` for movies.
     - `/data/music` for music.
     - `/data/audiobooks` for an audiobook music library.

Media libraries are bind-mounted from the same host paths used by Sonarr/Radarr/Lidarr (defaults under `/mnt/unraid/media/`).
An idempotent startup hook ensures the named `/transcode` volume remains
writable by the configured `PUID`/`PGID`.

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Direct via `http://host:32400/web`, or via Caddy reverse proxy         |
| **Network**| Plex uses host networking for direct clients and LAN discovery; a port-32400-only proxy preserves segmented `ingress-public` and `media-services` access |
| **Image**  | `lscr.io/linuxserver/plex:latest`                                      |
| **Env**    | `TZ`, `PUID`, `PGID`, `PLEX_VERSION`, `PLEX_*_PATH`, optional `PLEX_CLAIM` |
| **Storage**| Local config/transcode volumes; host media → `/data/{tv,movies,music,audiobooks}`; audiobooks are read-only |

Plex can expose `/data/audiobooks` as a separate music library. Audiobookshelf
remains the preferred audiobook client because it understands narrators,
chapters, and listening progress.

### Optional Photos library

Set `PLEX_PHOTOS_PATH` to an existing, verified photo library directory and include
`docker-compose.photos.yml` with the base file for every deployment. The override
mounts it read-only at `/data/photos` and refuses a missing source. Preparation
does not create or enable the directory. In Portainer or another deployment
manager, merge the bind into the active project instead of deploying a second
copy of Plex.

```bash
docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.photos.yml up -d
```

Point the Photos library at `/data/photos`. Select only the originals intended for
Plex's photo audience; Plex library access is separate from Immich permissions.
Keep managed originals read-only and exclude upload staging, thumbnails and
encoded-video caches. The override can be combined with the DVR override in
either order. Media stays outside app-data backups.
A readable mount does not add image-format support. Check scanner coverage and
decoded previews, and preserve unsupported originals in their owning library.

## Direct connections and Remote Access

Plex displays **Indirect** or **Not connected directly** when the client has
fallen back to Plex Relay. This stack uses host networking so Plex advertises
the Docker host's LAN address instead of an unreachable container address.
Host networking exposes Plex's listeners directly on every host interface, so
the host firewall and router rules are security-critical.

The `plex-network-proxy` sidecar exposes only Plex HTTP port `32400` to the
`ingress-public` and `media-services` Docker networks under the network alias
`plex`. Caddy, Kometa, Tautulli, and other trusted integrations can therefore
continue using `http://plex:32400` without attaching the host-networked Plex
process to those bridge networks.

For remote clients:

1. Give the Docker host a DHCP reservation or static LAN address.
2. Forward `PLEX_REMOTE_PORT` **TCP** on the router to port `32400` TCP at that
   host address. Do not forward the UDP discovery or companion ports to the
   internet; restrict those ports to the LAN in the host firewall.
3. In Plex Web, open **Settings > Server > Remote Access**, enable
   **Manually specify public port**, enter the value of `PLEX_REMOTE_PORT`, and
   select **Apply** or **Retry**. The public and private connection indicators
   should both turn green.
4. Allow the same TCP port through the host firewall, if one is enabled.
5. Test from outside the LAN, such as a phone with Wi-Fi disabled. A test from
   inside the LAN also requires router hairpin NAT or split-horizon DNS.

If this still fails, check whether the router's WAN address differs from the
public address reported by the ISP. That normally indicates double NAT or
carrier-grade NAT (CGNAT). Forward the port on both routers, bridge the upstream
router, or request a public IPv4 address from the ISP. An inbound VPN is the
safer alternative when no public address is available.

For local clients, keep **Enable local network discovery (GDM)** enabled under
**Settings > Server > Network** and leave **Secure connections** at Plex's
recommended **Preferred** setting. Host networking lets GDM announce the
server directly on the LAN. Do not add LAN
ranges to **List of IP addresses and networks that are allowed without auth**;
that setting grants unauthenticated clients owner-level access.

To verify playback, open the Plex Dashboard while streaming and inspect the
session. It should say **Local** or **Remote** and **Direct Play** (or direct
stream/transcode when the media requires it), not **Indirect**. Set **Internet
upload speed** to the measured upstream rate; Plex reserves part of that value
for non-streaming traffic. Keep transcoder quality at **Automatic** and enable
hardware acceleration only when the host has a supported GPU and Plex Pass.

## NVIDIA runtime and VM handoff

This stack requires the NVIDIA Container Runtime registered with Docker as
`nvidia`. It selects the GPU with `NVIDIA_VISIBLE_DEVICES=all` and
`runtime: nvidia`, rather than a Docker GPU device reservation. On NVIDIA Container Toolkit
1.20.2 with runtime mode `auto`, this uses JIT-CDI to resolve driver libraries at
each container start. This avoids retaining paths to a removed driver version in
Docker's native CDI container configuration after an NVIDIA update. Verify the
runtime mode and toolkit behavior on the deployment host; see
[NVIDIA's JIT-CDI documentation](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html#jit-cdi-mode).

When lending the GPU to a VM, the host's handoff manager must record which
containers were running, stop GPU users, and restore only that recorded set after
the VM releases the GPU. Driver binding alone is insufficient: check `nvidia-smi`
and refresh CDI before resuming services. Retain failed restoration entries and
retry after the VM is off; keep that recovery state across host reboots. A
container start does not prove playback, so verify media access and an actual
hardware transcode after a host-specific handoff change. Preparation does not
configure Docker, libvirt, or host recovery services.

## NAS media and stale handles

For NFS media on Unraid, prefer a host-restricted export of the underlying pool
filesystem when the complete library resides on that pool. A FUSE user-share
export can expire inode mappings and leave a container's bind root stale even
while a freshly resolved host path is readable. Exporting the stable backing
filesystem avoids that expiry layer. Confirm that no library files reside on
other array disks or pools before selecting a direct pool path. See
[Unraid's NFS settings](https://docs.unraid.net/unraid-os/getting-started/set-up-unraid/customize-unraid-settings/#nfs-network-file-system).

Use an unused, persistent NFS filesystem ID, restrict the export to the intended
client, and refuse export while the backing pool is unmounted. Mount that export
at a dedicated host path, then set the `PLEX_*_PATH` values to its existing
subdirectories. Preserve the container's `/data/...` paths so library records and
watch history stay bound to the same files. Order Docker startup after the host
mount; preparation does not create a mount or change host startup configuration.
Keep the previous shared mount available to unrelated consumers.

The bind definitions refuse to create missing source directories. Docker health
checks require both `/identity` and readable media-directory metadata, including
`/data/dvr` and `/data/photos` when their optional binds are present. Mount presence
is checked independently of directory readability so a stale bind cannot be
silently skipped. An external `/identity` probe alone tests only
the API. Health does not prove every file can play, so verify authenticated media
reads and compare in-place inventories and representative hashes after a cutover.

## NVIDIA library discovery

The Compose definition sets
`LD_LIBRARY_PATH=/usr/lib` so Plex can find NVIDIA
libraries injected into `/usr/lib` by the NVIDIA Container Toolkit in CDI mode,
while its own runtime retains the bundled library search path. Keeping the
container-wide override limited to `/usr/lib` also preserves system tools such as
`curl`. A working `nvidia-smi` alone does
not prove Plex can load CUDA. If logs report `Cannot load libcuda.so.1` despite
that file existing, check the effective container environment and apply this
setting through the deployment owner, then recreate only Plex. A restart alone
does not apply a Compose environment change. Preparation and ingress need no
changes for this setting.

Verify a playback session that requires video conversion: Plex should report a
hardware decoder/encoder and `nvidia-smi` should show the Plex Transcoder process.
See the [upstream library-discovery issue](https://github.com/linuxserver/docker-plex/issues/432).

## Browser playback with audio but no picture

Inspect the affected session's video decision and codec. HEVC Main 10 video can
remain unchanged when Plex copies the video and converts only audio. On Plex
Media Server 1.43.5, `TranscoderHEVCEncodingMode=never` prevents HEVC encoding; it
does not prevent copying existing HEVC video. GPU visibility and a successful
H.264 test therefore do not establish that the affected browser can display its
current stream.

For a browser that advertises HEVC support but produces audio without a picture,
turn off **Direct Play** and **Direct Stream** under **Plex Web → Debug**, save,
and reopen the item. These client settings force video conversion and persist
with that browser's Plex Web settings. Verify the renewed session reports H.264
video conversion, then confirm a visible picture on the client. Both switches
matter: disabling Direct Play alone can still permit HEVC video copying. Restore
these options only after verifying the browser's original-codec playback works.

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
plex.home, plex.local {
  tls internal
  reverse_proxy host.docker.internal:32400
}
```

Caddy is useful for the browser UI, but Plex apps should use Plex's native
direct TCP Remote Access path above. Do not put media traffic through a
Cloudflare Tunnel or Cloudflare Access: Access authentication is not understood
by Plex clients and a tunnel does not make Plex Remote Access direct. If a
custom reverse-proxy URL is deliberately used, add its HTTPS URL under
**Settings > Server > Network > Custom server access URLs** and preserve the
headers shown in `caddy_snippet.conf.example`.

The Caddy example contains placeholder names. Replace them in the local,
ignored Caddy snippet; never commit a real hostname or API token.

## Dedicated DVR storage

Keep DVR recordings separate from movie/TV directories managed by other tools.
The optional `docker-compose.dvr.yml` binds an existing `PLEX_DVR_PATH` to
`/data/dvr` and refuses to create a missing source. Verify the intended remote
filesystem before creating a directory such as `media/dvr/plex`, with `tv/`
and `movies/` beneath it and ownership matching `PUID`/`PGID` and the export.
Set the path in private `stack.env`, then explicitly combine the base Compose
file, existing overrides and the DVR override when deploying. Preparation does
not create this directory or enable the mount.

Create dedicated TV/movie libraries pointing at `/data/dvr/tv` and
`/data/dvr/movies`. Select the DVR library when scheduling a recording.
Recording retention is a per-series setting, not a universal DVR default.
Avoid applying it to an existing show library shared with Sonarr or other
download tools. The opt-in [Dispatcharr maintenance jobs](../dispatcharr/README.md#optional-host-maintenance)
can apply bounded retention to new series in explicitly selected DVR libraries.
Use **Detect commercials and mark for skip** to preserve the recorded footage.
Back up DVR files separately and include native Plex database snapshots when
the service is live. Preserve existing libraries and recording rules when
adding the optional mount.

## Media preparation prerequisite

Fix confirmed library matches and tags through Plex's native metadata editor
before adding downstream channel exceptions. Inspect the actual file and
runtime when distinguishing remakes, combined editions and DVD compilations.
Preserve rating keys, file bindings and watch history. Keep valid premiere or
regional release dates, and lock a verified correction when the provider still
supplies the wrong value. Do not invent ratings for unrated compilations.
After synchronizing ErsatzTV, verify its imported fields, search membership
and regenerated guide. See its [metadata and filter guidance](../ersatztv/README.md).

Check **Edit show > Advanced > Episode ordering** against the numbering on disk.
Plex's default TMDB order and TVDB's aired order can group pilots, split episodes
and anthology seasons differently. A correct series match can still produce
wrong titles or generic `Episode N` entries when the ordering differs. Apply a
verified per-show override, refresh its metadata, and compare episode titles
with the files while preserving rating keys and watch history. TVDB's Justice
League order includes Unlimited as seasons 3–5, so that layout does not itself
require moving or splitting the files. Keep genuinely untitled episodes intact.

Use Plex labels for operator decisions that differ from a provider's valid
secondary genres. For example, `ETV Sports Exclude` can keep a gaming crossover
out of Sports Cinema without removing its genre tags. Label a confirmed corrupt
copy `ETV Quarantine` until a replacement passes media checks. Remove that label
after verifying the replacement and resynchronizing the channel library.

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.
