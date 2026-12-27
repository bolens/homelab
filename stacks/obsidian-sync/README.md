# Obsidian vault sync

Obsidian vault files stay in an existing host directory and sync with clients through authenticated WebDAV. Apache serves the files. Caddy forwards WebDAV traffic from a private tunnel network.

[Apache mod_dav documentation](https://httpd.apache.org/docs/2.4/mod/mod_dav.html) · [Remotely Save for Obsidian](https://community.obsidian.md/plugins/remotely-save)

## Prepare and deploy

1. Run `./prepare-stack.sh`. It creates the local environment and Caddy examples if absent.
2. Set `VAULT_ROOT` to the existing parent directory of the vaults. Verify the filesystem and set `VAULT_UID` and `VAULT_GID` to an account that can modify vault contents. Compose refuses to create a missing host path.
3. Store the WebDAV username and a randomly generated password in Infisical under the stack project at `prod:/`. Stage a bcrypt htpasswd file using `htpasswd -niB` with the password on standard input. Give the hash file mode `0600` and make it readable by `VAULT_UID`. Set `WEBDAV_AUTH_FILE` to its absolute host path.
4. Set `DAV_HOSTNAME` and `DAV_INGRESS_NETWORK`. The network must exist and be shared with the Cloudflare Tunnel connector.
5. Run `docker compose --env-file stack.env config --quiet` and `docker compose --env-file stack.env up -d`. Map the HTTPS hostname in Cloudflare Tunnel to `http://obsidian-sync-caddy:8080`, preserving the original Host header. Apache stays on the internal Compose network.

Apache requires WebDAV Basic authentication. Clients use HTTPS through the tunnel. Caddy sets `Cache-Control: private, no-store` on DAV responses. The proxy rejects direct access to dotfiles and writes to top-level vault roots. Apache also denies direct dotfile access. Authenticated DAV directory listings can include dotfile names. Keep each client's configuration local.

## Connect a vault

Give each device its own local vault directory. Use the exact server folder name as the local vault name or explicitly set the remote base folder in the client. In Remotely Save, select WebDAV with Basic authentication, enter the HTTPS origin and the Infisical credentials, and use depth `1`. Keep configuration-directory synchronization disabled. Start with a download-only first sync for a new device, confirm the notes and attachments, and then enable bidirectional sync. A client already editing the server's files through a network share should switch to a separate local directory before enabling file sync.

For an unattended desktop client, rclone bisync can synchronize a separate
local working copy. Use the WebDAV backend with the `rclone` vendor setting
to enable modification-time comparison. Exclude dotfiles and first initialize
against a clean working directory. Keep the client config owner-only.

Cloudflare imposes a per-request upload limit according to the zone's plan. An attachment above that limit needs a supported chunked upload or a private route to the origin with equivalent authentication.

## Optional remote access for large uploads

Run the private ingress on a host enrolled in NetBird. Use a separate DNS name
from the public tunnel. Set `DAV_TAILNET_HOSTNAME`, `DAV_NETBIRD_IP`, and
`DAV_NETBIRD_CIDR` in `stack.env`.

Configure `tailnet_caddy_snippet.conf.example` for a trusted certificate via
DNS-01. Supply `CLOUDFLARE_API_TOKEN` from Infisical through an owner-only
environment cache outside the stack source. Keep `tailnet_caddy_data` for
certificate renewal. The TLS proxy publishes only on loopback.

Retain the private DNS environment cache in the deployment owner's `env_file`
when recreating the tailnet TLS proxy. An explicit empty
`CLOUDFLARE_API_TOKEN` in `environment` overrides the same key from `env_file`.
Remove that empty override or supply the established interpolation input, then
compare the resolved model with the running service. Keep the cache outside
tracked stack sources, and validate the candidate with the existing cache before
recreation. Never pass token values in command-line arguments.

The optional `docker-compose.vpn-listeners.yml` uses host networking and the
bind-service capability to accept TCP 443 on the NetBird address. The listener
checks the NetBird peer subnet and forwards TLS to the loopback proxy, so it can
start before or after NetBird. Keep WebDAV authentication enabled and restrict
TCP 443 to trusted NetBird peers.

```bash
docker compose --env-file stack.env --env-file /secure/path/dns.env \
  -f docker-compose.yml -f docker-compose.tailnet.yml \
  -f docker-compose.vpn-listeners.yml \
  up -d --no-deps obsidian-sync-tailnet obsidian-sync-netbird
```

Use a NetBird custom DNS zone for the private name with the NetBird address.
Distribute it to the approved application peers and allow them to reach TCP
443 on the origin peer. Devices keep one WebDAV URL and their existing vault
and credentials. Do not publish the private address in public DNS.

Verify a file larger than the public upload cap over NetBird. Check that the
private listeners reject connections from the LAN and that the public tunnel
still serves authenticated WebDAV.

## Move an rclone client to the private address

A client in the same home as the server should use the private address. Over
the public one, every folder listing leaves through the home upload and comes
back. Bisync lists every folder on each run, even when nothing changed.

Bisync names its saved state after the remote. Keep the remote's name and
change only its `url`; no `--resync` is needed. Do not run with a different
workdir or filters file during the switch.

1. Check that the private name resolves to the NetBird address, and that an
   unauthenticated request returns `401` with a trusted certificate:

   ```bash
   curl -sS -o /dev/null -w '%{http_code} %{remote_ip}\n' https://obsidian-private.example.com/
   ```

2. Stop the sync timers and wait for any running sync to finish.
3. Copy the rclone configuration to an owner-only backup, then change `url` to
   the private address.
4. Run the client's own sync command with `--dry-run`. It should plan no
   deletions and must not ask for `--resync`. Stop here if it does.
5. Run one normal sync per vault, check its log, and start the timers.

To go back, stop the timers, restore the backup, run one sync and start the
timers. The private address needs NetBird on both machines. While it is down,
syncs fail and the next successful run catches up. Phones and other clients can
keep using either address.

## Verify and recover

Check that unauthenticated HTTPS returns `401`. Authenticated `PROPFIND` with `Depth: 1` against an existing vault should return `207`. Verify a new disposable file can be written, read back, and removed. Check that Apache is healthy and both containers have zero unexpected restarts.

Vault contents are application data. Include them in the site's application-data backup policy and check recovery in isolation before relying on sync for everyday edits. Keep the deployment files and Infisical recovery access. For upgrades, keep the accepted image and verify the WebDAV checks against a fixture before updating production.
