# Pi-hole Stack

This stack runs Pi-hole for network-wide ad blocking and DNS filtering in Docker.


## Usage

1. Copy `stack.env.example` to `stack.env` and edit as needed (set the administrator password).
2. Copy `../../shared.env.example` to `../../shared.env` (if not already present) and set your timezone/locale. This file is shared by all stacks.
3. Generate a strong password for the Pi-hole web UI:
   ```sh
   openssl rand -base64 32
   ```
   Set the output as `FTLCONF_webserver_api_password` in `stack.env`. Pi-hole v6 uses this setting instead of the legacy `WEBPASSWORD` name.
4. Start the stack (from this directory):
   ```sh
   docker compose --env-file stack.env --env-file ../../shared.env up -d
   ```
5. Access the web UI via Caddy reverse proxy (see below).

### Caddy reverse proxy

All internal web access to Pi-hole should be routed through Caddy. Copy `caddy_snippet.conf.example` to your private `caddy_snippet.conf` and adapt the hostnames. The supplied example exposes the administrative UI on local hostnames. Do **not** expose port 80 directly; Caddy will proxy requests to the container on the Docker network.

Example Caddy snippet:
```caddyfile
pihole.home, pihole.local {
   tls internal
   reverse_proxy pihole:80
}

pihole.example.com {
   tls {
      dns cloudflare {env.CLOUDFLARE_API_TOKEN}
   }
   reverse_proxy pihole:80
}

http://pihole.example.com {
   reverse_proxy pihole:80
}
```


## Volumes
- `pihole_etc`: Stores Pi-hole configuration and data.
- `pihole_dnsmasq`: Stores custom DNSMasq configuration.

## Reference
- [Pi-hole Docker Image](https://hub.docker.com/r/pihole/pihole)
- [Pi-hole Docs](https://docs.pi-hole.net/)

## Secret delivery and recovery

For Infisical-backed deployments, store `FTLCONF_webserver_api_password` in
`prod:/`. Export only that key to a private local cache, inject it through an
explicit Compose override, and use the same wrapper for every lifecycle command.
Verify the resolved configuration and administrator login before removing the old
password assignment from `stack.env` and any separate `.env`. Remove obsolete
`WEBPASSWORD` assignments too. Existing environment-controlled settings require a
container recreation to change.

Keep cache directories mode `0700` and cache files mode `0600`, outside Git. The
cache supports startup when Infisical is unavailable. It is a local delivery copy,
not a separate source for editing credentials. Pi-hole also retains its native
password verifier in persistent application data.

Before updates or password changes, back up both named volumes and deployment
configuration. With Restic, restore the selected snapshot to an isolated location
with content verification enabled. Check SQLite integrity, configured lists,
client groups, local records, and settings. Rehearse the candidate against those
copies without external network access. After deployment, test authenticated
administration, denial of anonymous administrative requests, public and local DNS
resolution, and blocking of a domain from an enabled configured list. Roll back
with the previous image and verified data together if preservation checks fail.

## Optional DNS deployment

Pi-hole overlaps with AdGuard Home's filtering role. It can provide an alternative
interface or a separate DNS endpoint, but it adds another policy and credential
set to maintain. Two working AdGuard Home instances backed by Unbound already
provide filtering and recursive resolution. An unused Pi-hole can remain stopped.
Before stopping it, check host and container resolvers, AdGuard upstreams, Unbound
forwarding, and router or DHCP configuration for dependencies. Local checks do
not establish which DNS servers remote clients received through DHCP.

Keep persistent volumes and the cache-backed deployment wrapper when retiring a
validated instance. Remove its stopped container without `-v` if needed to free
an image. Remove only unshared images whose immutable registry references remain
available. A later start must pull the recorded image before recreation.
