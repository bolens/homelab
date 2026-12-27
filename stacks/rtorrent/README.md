# rTorrent

rTorrent download daemon with no web interface. It stores session state and its
SCGI socket in the `rtorrent_data` volume, and downloads in the shared external
`torrents_manual` volume. rTorrent is built from Alpine's maintained package
rather than the abandoned `jesec/rtorrent` image.

Web interfaces are separate stacks that connect to this daemon's socket:

- [Flood](../flood/README.md): modern UI, also used as a download client by the
  *arr applications.
- [ruTorrent](../rutorrent/README.md): full-featured classic UI with plugins.

Both can run at the same time against the same torrents. Deploy them on the same
Docker host as this stack, after it.

## Prepare and deploy

```bash
./prepare-stack.sh
docker compose up -d
```

The preparation script creates the `torrents` network and `torrents_manual`
volume when Docker is available. Peer traffic uses host port `49160` over TCP and
UDP. Review `stack.env` before deployment.

## Shared socket

`rtorrent.rc` opens the SCGI socket at `rtorrent.sock` inside the data volume.
The socket is owned by UID 1001 and only its owner can write to it, so every UI
container that connects must run as `1001:1001`. The UIs mount the same volume,
named by `RTORRENT_DATA_VOLUME`. Its default, `flood_rtorrent_data`, is the name
the volume had when rTorrent shipped inside the Flood stack, so existing session
state is reused without copying.

### Moving from the combined Flood stack

Earlier versions ran rTorrent inside `stacks/flood`. To split an existing
deployment, back up and restore-check `flood_rtorrent_data` and the Flood data
volume first. Stop and remove only the old `rtorrent` container, keeping its
volumes. Deploy this stack with the same `RTORRENT_DATA_VOLUME`, confirm
rTorrent loads its existing session, then recreate Flood from its updated stack.
Do not run two rTorrent instances against the same session directory.

## Separate instances

Run more than one daemon, for example a private-tracker instance and a public one,
by deploying this directory again under another Compose project with its own env
file:

```bash
cp stack.env.example public.env   # then edit it
docker compose -p rtorrent-public --env-file public.env \
  -f docker-compose.yml -f docker-compose.vpn.yml up -d
```

Give each instance a distinct `RTORRENT_INSTANCE` (container and host name),
`RTORRENT_DATA_VOLUME` (session and socket), `RTORRENT_DOWNLOADS_VOLUME` (create
it first with `docker volume create`) and `RTORRENT_PEER_PORT`. Instances never
share a session directory. Point a Flood or ruTorrent deployment at an instance
with the same `RTORRENT_DATA_VOLUME` and `RTORRENT_DOWNLOADS_VOLUME`, and a
distinct container name.

### VPN-only instance

`docker-compose.vpn.yml` runs rTorrent inside the network namespace of the
existing [Gluetun](../gluetun/README.md) container named by
`RTORRENT_VPN_CONTAINER`. All traffic leaves through the VPN, and Gluetun's
firewall blocks it when the tunnel is down. The override removes the host peer
port and Docker networks. For incoming peers, enable port forwarding at the VPN
provider, allow the port in Gluetun with `FIREWALL_VPN_INPUT_PORTS`, and set the
same `RTORRENT_PEER_PORT`. Start Gluetun first. Recreating Gluetun detaches the
instance, so recreate rTorrent afterwards. The UIs still connect over the shared
socket volume, which does not use the network.

## Session lock recovery

rTorrent runs as PID 1 and records `hostname:+PID` in `session/rtorrent.lock`.
After an unclean exit, that lock names a live PID 1 on the same hostname, so
every restart used to fail with `Could not lock session directory`. The service
now uses a fixed hostname, `RTORRENT_INSTANCE` (default `rtorrent`), and its
entrypoint removes a lock only when the lock names that hostname. A lock written by any other host, including a
container created before this change, still blocks startup.

Otherwise, `Could not lock session directory` can indicate an active rTorrent instance or a
lock left by an old container. Identify every container mounting the data volume
and confirm that the recorded lock owner and any other rTorrent process are gone.
Stop rTorrent and the UIs before backing up their state and affected downloads.
Verify an isolated restore before removing only the proven stale
`session/rtorrent.lock`. Restart the existing containers and check rTorrent's
running state, restart count, session records, and UI connectivity. Preserve
all torrent session files and downloads. Never remove a lock held by a running
instance.

## Librarr downloads

Verify the intended remote mount before creating dedicated empty directories
`downloads/librarr/{ebooks,audiobooks,manga}`. Give the applications shared group
write access. Set `RTORRENT_LIBRARR_DOWNLOADS_PATH` to that existing download root
and `LIBRARR_MEDIA_GID` to its group, and select `docker-compose.librarr.yml`
alongside all existing overrides. It adds a narrow bind at
`/data/downloads/librarr`. Apply the matching Flood override too, so Flood's
allowed paths include it. Existing `/downloads` and torrent state remain in their
original volumes. Do not rerun the recursive initialization service. Deploy only
`rtorrent` with `--no-deps` after verified backups.

Librarr's optional [Flood adapter](../librarr/README.md#flood--rtorrent) uses the
same rTorrent Unix socket. No socket TCP port or public adapter route is added.
