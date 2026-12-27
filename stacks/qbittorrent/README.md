# qBittorrent + VPN (Gluetun)

Torrent client with **all traffic routed through a VPN** (Gluetun). Intended
for automated downloads from the *arr apps. The media tree is mounted once at
`/data`, allowing hardlinked imports that preserve seeding without duplicating
file data.

**Website (qBittorrent):** https://www.qbittorrent.org/  
**Docs (Gluetun):** https://github.com/qdm12/gluetun/wiki  
**Gluetun GitHub:** https://github.com/qdm12/gluetun  
**Gluetun wiki (providers):** https://github.com/qdm12/gluetun-wiki  

## Hostname and access

- **Primary hostname:** `qbittorrent.yourdomain.com` (via Caddy; no host port for the Web UI).
- **Internal URL for *arr stacks:** `http://qbittorrent:8080` (container name `qbittorrent` is the Gluetun container exposing qBittorrent's Web UI and API).

## Quick start

1. **Shared network and volume** (once per host, if not already present):

   ```bash
   docker network create torrents
   mkdir -p /mnt/unraid/media/downloads/torrents
   ```

   For external volume naming and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

2. **Environment**

   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ`, `PUID`, `PGID`.
   - Configure Gluetun VPN: set `VPN_SERVICE_PROVIDER` and provider-specific variables (e.g. custom WireGuard keys, or Mullvad/NordVPN/ProtonVPN env vars). See [Gluetun wiki](https://github.com/qdm12/gluetun/wiki) and the [provider wiki](https://github.com/qdm12/gluetun-wiki).

3. **Deploy**

   From this directory:

   ```bash
   docker compose up -d
   ```

4. **First run**

   - Access the qBittorrent Web UI via Caddy (e.g. `https://qbittorrent.yourdomain.com`). Default login is `admin` / `adminadmin`; change it in the UI.
   - Set qBittorrent's default save path to `/data/downloads/torrents`.
   - In Sonarr/Radarr/Lidarr/Readarr, add a download client:
     **qBittorrent**, host `qbittorrent`, port `8080`, and the credentials you
     set.
   - Set the torrent listening port in qBittorrent. For incoming peers, use your VPN provider's port forwarding (configure in Gluetun; see Gluetun docs). No host port binding is used; Caddy handles all HTTP access to the Web UI.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Web UI and API on port 8080 inside the stack; **only via Caddy** (no host ports). |
| **Networks** | `torrents` (for *arr and peers), `ingress-admin` (for Caddy). |
| **Ports** | No host port bindings. Torrent listening port 6881 is internal; for incoming peers use your VPN provider's port forwarding in Gluetun and set that port in qBittorrent's connection settings. |
| **Env** | `TZ`, `PUID`, `PGID`; Gluetun: `VPN_SERVICE_PROVIDER`, `VPN_TYPE`, and provider-specific vars (see `stack.env.example` and Gluetun docs). |
| **Storage** | `qbittorrent_config` → qBittorrent config; `${QBITTORRENT_MEDIA_PATH}` → `/data` |

## Caddy reverse proxy

Add a site block for the Web UI (example with internal TLS):

```caddyfile
qbittorrent.yourdomain.com {
  tls internal
  reverse_proxy qbittorrent:8080
}
```

## How this fits with rTorrent

- Automated torrents use this qBittorrent+VPN stack on the `torrents`
  network. Downloads and libraries must remain below the same `/data` mount
  for hardlinks to work.
- **Manual / private-tracker torrents** can use the [rTorrent](../rtorrent/README.md) stack, with the Flood or ruTorrent UI, on `torrents_manual`, so automated and manual traffic stay separate.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Librarr

[Librarr](../librarr/README.md) can use `http://gluetun:8080` on the shared
`torrents` network; qBittorrent shares Gluetun's network namespace. Configure
credentials in Librarr and use the same host media root for
`QBITTORRENT_MEDIA_PATH` and `LIBRARR_MEDIA_PATH`, mounted at `/data` in both.
Librarr uses its own `librarr-ebooks`, `librarr-audiobooks` and `librarr-manga`
categories under `/data/downloads/torrents/librarr/`. Its copy imports and disabled
automatic removal preserve seeding. Existing Bookshelf categories remain separate.
This routes torrent-client traffic through the VPN; Librarr direct downloads use
Librarr's ordinary egress.
