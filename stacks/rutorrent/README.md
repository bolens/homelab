# ruTorrent

ruTorrent web interface for the rTorrent daemon stack. This image contains only
the web UI. It bundles no rTorrent and publishes no peer port: it connects to the
daemon's SCGI socket, so it controls the same torrents as Flood. Run both UIs
together when you need ruTorrent's plugins and Flood's interface.

The daemon is [`stacks/rtorrent`](../rtorrent/README.md), and the other UI is
[Flood](../flood/README.md). Upstream: [ruTorrent](https://github.com/Novik/ruTorrent).

**Source:** https://github.com/Novik/ruTorrent

## Prepare and deploy

Deploy `stacks/rtorrent` first, on the same Docker host. Then:

```bash
./prepare-stack.sh
docker compose up -d
```

`RTORRENT_DATA_VOLUME` must name the same volume as in the rTorrent stack. The
container runs as UID 1001 because only rTorrent's UID can write to the socket,
and mounts the volume read-only; connecting to a socket does not need a writable
mount. Downloads appear at `/downloads`, the same path rTorrent uses.

The UI listens on container port `8080` on `ingress-admin`. ruTorrent has no login
of its own: put it behind Caddy with forward authentication or another access
policy, and never publish the port. Settings, per-user data and uploaded torrent
files are kept in the `rutorrent_share` volume.

## Image

GitHub Actions builds `ghcr.io/bolens/homelab-rutorrent` from this directory's
Dockerfile: pinned Alpine with PHP 8.5 and a checksum-verified ruTorrent release,
served by PHP's built-in server with four workers. Set `RUTORRENT_IMAGE` to the
Harbor copy, or build locally with `docker compose build`. Update
`RUTORRENT_VERSION` and `RUTORRENT_SHA256` together.

## Plugin limits

ruTorrent normally runs on the same host as rTorrent. Some plugins ask rTorrent
to run PHP or helper programs, which the rTorrent container does not have. The
web UI, torrent management, filtering, labels and most display plugins work.
Plugins that schedule work inside rTorrent, such as `autotools`, `scheduler`,
`ratio` and `rss` background updates, report errors and should be disabled in
`conf/plugins.ini` if they are noisy. Media plugins such as `mediainfo`,
`screenshots` and `spectrogram` need tools that are not installed.
