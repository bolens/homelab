# Flood

Flood is a web interface for the rTorrent daemon stack. It connects to that
daemon's SCGI socket and shares the `torrents_manual` download volume. Deploy
rTorrent first, on the same Docker host. ruTorrent can run alongside Flood
against the same torrents when you need its plugins.

The daemon is [`stacks/rtorrent`](../rtorrent/README.md); the other UI is
[ruTorrent](../rutorrent/README.md).

## Prepare and deploy

```bash
./prepare-stack.sh
docker compose up -d
```

Review `stack.env` before deployment. The preparation script creates the
required `ingress-admin` and `torrents` networks and the external
`torrents_manual` volume when Docker is available.

Flood listens on container port `3000` and is intended to be reached through
Caddy on the dedicated `ingress-admin` network. Application state is stored in
`flood_data`. It runs as UID 1001 because only rTorrent's UID can write to the
socket. `RTORRENT_DATA_VOLUME` must name the same volume as in the rTorrent stack.

## Session lock recovery

Session locks belong to rTorrent. See
[rTorrent session lock recovery](../rtorrent/README.md#session-lock-recovery).

## Persistent accounts

Flood must run with `--rundir=/data`. Its default runtime directory is under the
container user's home. Mounting `/data` without selecting it leaves accounts and
the session-signing secret in the disposable container layer. Before recreating
an older deployment, stop Flood and back up both `/data` and the actual runtime
directory. Verify isolated copies, then migrate the complete runtime into the
persistent volume with ownership matching UID/GID 1001. Preserve user hashes,
`flood.secret`, per-user settings, and connection configuration. Do not overwrite
a nonempty destination without reviewing both copies. Verify the same account
before and after recreation.

## Librarr downloads

Prepare the shared directories as described in
[rTorrent's Librarr downloads](../rtorrent/README.md#librarr-downloads) and apply
its override first. Then set `FLOOD_LIBRARR_DOWNLOADS_PATH` to the same download
root and `LIBRARR_MEDIA_GID` to its group, and select this stack's
`docker-compose.librarr.yml` alongside all existing overrides. It binds the root at
`/data/downloads/librarr` and extends Flood's allowed paths. Deploy only `flood`
after verified backups.

Librarr's optional [Flood adapter](../librarr/README.md#flood--rtorrent) uses the
existing rTorrent Unix socket. No socket TCP port or public adapter route is added.
The adapter submits and reads only its configured categories and paths. It refuses
torrent removal. Bookshelf also supports a native Flood download client; use its
own dedicated tag if enabling it.
