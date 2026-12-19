# copyparty – file server

[copyparty](https://github.com/9001/copyparty) shares a host directory through a web UI with resumable chunked uploads, thumbnails, media playback, search, WebDAV and expiring share links. This example runs the `ac` edition (thumbnails and audio transcoding) behind Caddy with one administrator account. It replaces the retired Seafile and OASIS examples.

**Repository and docs:** https://github.com/9001/copyparty<br>
**Docker image:** https://hub.docker.com/r/copyparty/ac

To move existing files over, see [Migrating from Seafile or OASIS](#migrating-from-seafile-or-oasis).

copyparty does not provide two-way desktop sync, file version history or a trash folder. Use [Syncthing](../syncthing/README.md) or [Nextcloud](../nextcloud/README.md) when you need those.

## Fresh installation

1. Choose the host directory to share and make sure the container user (`PUID`/`PGID`) owns it. Preparation requires the directory to exist and never creates it, so a missing remote mount fails instead of filling local disk.
2. Run `./prepare-stack.sh`. It copies `stack.env`, `copyparty.conf` and `caddy_snippet.conf` from their examples without overwriting existing files, mirrors `stack.env` into `.env` for Compose interpolation and ensures the `ingress-public` network exists. It does not start containers.
3. Edit `stack.env`: set `COPYPARTY_DATA_PATH`, `PUID`, `PGID` and the non-secret `COPYPARTY_ADMIN_USER`. Rerun preparation afterwards to refresh `.env`.
4. Store the administrator password in Infisical and stage it privately (see [Credentials](#credentials)).
5. Replace the placeholder hostname in `caddy_snippet.conf`, then reload Caddy.
6. Deploy from this directory with the credential override:

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.infisical.yml up -d
   ```

7. Sign in at your HTTPS hostname with the administrator account and upload a test file.

## Runtime contract

| Item | Details |
| --- | --- |
| Access | Caddy only (`reverse_proxy copyparty:3923`); no host ports. FTP, SFTP and SMB stay off because they would need published ports. |
| Network | External `ingress-public` |
| Files | `COPYPARTY_DATA_PATH` is bind-mounted at `/w` and shared at `/`. Files stay ordinary files on the host. |
| State | `copyparty_state` at `/cfg`: login sessions, share links, the file and media index (`/cfg/hists`) and copyparty's generated TLS certificate |
| Settings | `copyparty.conf`, mounted read-only at `/cfg/copyparty.conf` |
| Permissions | Only `COPYPARTY_ADMIN_USER` can read, write, move, delete and administer. Anonymous visitors get an empty listing and a login form. |
| Container | Runs as `PUID:PGID` with all capabilities dropped and `no-new-privileges` |

`usernames` is enabled, so a login needs both the username and the password. Without it, copyparty identifies an account by its password alone.

## Credentials

Keep `COPYPARTY_ADMIN_PASSWORD` in a dedicated copyparty Infisical project at `prod:/`. Generate it randomly, for example with `openssl rand -base64 33`, and never put it in `stack.env`, `.env` or `copyparty.conf`.

Stage it into the stack's owner-only `secrets/` directory with the [shared helper](../../scripts/stage-infisical-stack-env.py). `docker-compose.infisical.yml` adds that file to the container environment:

```bash
install -d -m 700 secrets
python3 ../../scripts/stage-infisical-stack-env.py copyparty \
  --domain https://secrets.example.com --project-id PROJECT_ID \
  --output secrets/infisical.env
```

The container refuses to start when `COPYPARTY_ADMIN_PASSWORD` is unset or empty. copyparty itself rejects an unset variable, and the Compose entrypoint guard rejects an empty one, which copyparty would otherwise accept as a blank password.

The helper refuses to overwrite an existing file. To refresh, stage into a new path and replace the accepted file only after checking it. Follow [Infisical delivery](../../documents/INFISICAL-DELIVERY.md).

copyparty expands `${VAR}` in its command-line arguments, but not in `[accounts]` or volume permissions inside a configuration file. Compose therefore passes the account and the volume as command arguments, written as `$${COPYPARTY_ADMIN_USER}` and `$${COPYPARTY_ADMIN_PASSWORD}`. The stored container command keeps those placeholders, and copyparty reads the values from its environment at startup. As with other environment-delivered credentials, anyone who can inspect the container can read the password.

To change the password, update it in Infisical, stage a new file and recreate the container.

## Ingress

Copy `caddy_snippet.conf.example` to `caddy_snippet.conf` and set your hostname. The example serves:

- `copyparty.home` and `copyparty.local` with Caddy's internal CA, for the LAN.
- `http://files.example.com` as the Cloudflare Tunnel origin. Point the tunnel's public hostname at Caddy port 80.
- `files.example.com` over HTTPS with a DNS-01 certificate, for private clients that resolve the hostname straight to Caddy, such as a split-DNS VPN.

copyparty uses its own accounts, so the hostname has no forward-auth guard. WebDAV clients could not complete a browser sign-in anyway. Each site sets `X-Real-IP` to the client address, taken from `Cf-Connecting-IP` on the tunnel origin, and replaces any value the client sent. `copyparty.conf` trusts that header only from private addresses, so copyparty's default brute-force ban (9 failed logins in an hour bans the address for 24 hours) applies to the real client.

Cloudflare limits a request body to 100 MB on most plans. copyparty's browser uploader splits files into smaller chunks, so the limit only affects WebDAV and plain `PUT` uploads of large files over the public hostname. Use the private hostname for those.

## Large or network shares

The example settings index every file on startup (`e2dsa`), hash file contents for deduplication and read media tags (`e2ts`). On a large library or a network mount, that reads every file. For an existing media library, replace those lines in `copyparty.conf` with:

```text
  e2d
  no-hash: .
```

`e2d` keeps the database that share links need for expiry. `no-hash: .` records only names, sizes and timestamps for files copyparty does index. Existing files are not scanned, so search covers only what has been uploaded or indexed since. Set `PUID`/`PGID` to the share's owner, for example `99`/`100` on an Unraid NFS export.

## Share links

`shr: /share` lets the administrator share a folder or selected files from the web UI, optionally with a password and an expiry time. Visitors need no account and see only the shared files. Shares are stored in `copyparty_state` and survive restarts.

## Backup and upgrades

Back up `copyparty_state` with your other application data: it holds share links and sessions. copyparty rebuilds the index and thumbnails if they are lost. Back up `COPYPARTY_DATA_PATH` according to what it holds. It is ordinary files and not part of an app-data backup.

To upgrade, change the image tag and digest, recreate the container, and check sign-in, a directory listing, an upload and an existing share link. Keep the previous image reference until the new one is verified.

## Migrating from Seafile or OASIS

Both examples are [retired](../../documents/RETIRED-STACKS.md), and their data does not convert automatically:

- **Seafile** stores files as content-addressed blocks in its data volume, not as a readable tree. Download each library through the Seafile web UI or a sync client into `COPYPARTY_DATA_PATH` before you stop Seafile. Users, share links, version history and trash do not transfer.
- **OASIS** stores plain files in its `oasis-storage` volume (`/home/storage` in the container). Copy that tree into `COPYPARTY_DATA_PATH`. Users and share links do not transfer.

After you verify the files in copyparty, stop the old stack. Keep its volumes until you no longer need a way back, then remove its Caddy routes, tunnel hostname and DNS records.
