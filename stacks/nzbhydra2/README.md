# NZBHydra 2

Meta search for Usenet indexers. NZBHydra 2 aggregates results from multiple NZB indexers, normalizes them, and exposes a Newznab-compatible API for apps like Sonarr, Radarr, Lidarr, and Prowlarr.

**Docs:** https://github.com/theotherp/nzbhydra2/wiki  
**GitHub:** https://github.com/theotherp/nzbhydra2  
**Docker image:** https://hub.docker.com/r/linuxserver/nzbhydra2  
**Releases:** https://github.com/theotherp/nzbhydra2/releases  

## Quick start

1. **Shared network**
   - Ensure the shared **usenet** network exists (once per host):
     ```bash
     docker network create usenet
     ```
   For external networks/volumes and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
2. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ`, `PUID`, and `PGID` as appropriate for your host.
3. **Deploy**
   - From this directory:
     ```bash
     docker compose up -d
     ```
   - Or deploy it as an Arcane project and set the same variables in the project **environment**.
4. **First run**
   - Access NZBHydra 2 via Caddy (for example `https://nzbhydra.home` or `https://nzbhydra.example.com`).
   - Complete the initial wizard:
     - Add your Usenet indexers (Newznab, etc.).
     - Set the base URL and API key.

Config is stored in the `nzbhydra2_config` named volume so it survives container upgrades and works from Arcane's Compose editor.

## Upgrading from NZBHydra 8

The pinned image runs NZBHydra 9.3.1. Its first startup migrates H2 from
2.1 to 2.4, which can take several minutes. Stop NZBHydra before backing up
the complete `nzbhydra2_config` volume and Compose/environment configuration.
Verify an isolated restore and retain the previous image reference before
upgrading. Let migration finish without interrupting startup.

Downloads, history, and statistics survive migration; cached search results
do not. Clients may need to repeat searches before downloading. Verify the
UI, indexers, history, and a client search afterward. Upstream retains the
old database for 14 days, but that copy does not replace a verified backup.
For rollback, stop NZBHydra and restore the pre-upgrade data and configuration
with the previous image.

The Newznab API remains compatible. Custom `/internalapi` clients must
handle CSRF protection or use the supported `/externalapi/v1` API. Upstream
recommends `stop_grace_period: 120s` for database compaction during shutdown.

See the [upstream migration notes](https://github.com/theotherp/nzbhydra2/releases/tag/v9.0.0).

## Configuration

| Item        | Details                                                                 |
|------------|-------------------------------------------------------------------------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `nzbhydra2:5076`)       |
| **Networks** | `ingress-admin` (for Caddy/monitoring) and `usenet` (shared usenet network) |
| **Image**  | `lscr.io/linuxserver/nzbhydra2:latest`                                 |
| **Env**    | `TZ`, `PUID`, `PGID`, optional `UMASK`                                 |
| **Storage**| `nzbhydra2_config` → `/config`                                         |

## Caddy reverse proxy

Example Caddy vhost (SANITIZED hostnames):

```text
nzbhydra.home, nzbhydra.local {
  tls internal
  reverse_proxy nzbhydra2:5076
}
```

Add a corresponding `nzbhydra.yourdomain.com` block in the public HTTPS section of your Caddyfile if you want to expose it via Cloudflare Tunnel (ideally protected by Cloudflare Access).

## Integration with *arr and Prowlarr

- **Indexer source:** In Sonarr/Radarr/Lidarr/Readarr and Prowlarr, add NZBHydra 2 as a Newznab-compatible indexer:
  - URL: `http://nzbhydra2:5076`
  - API key: from the NZBHydra 2 UI.
  - Categories: TV, Movies, Music, Books, etc., depending on the app.
- **Indexers upstream:** Configure all your Usenet indexers once in NZBHydra 2 and point Prowlarr (and/or the *arr apps directly) at NZBHydra 2 so you get unified search, history, and statistics.

## Updating from NZBHydra 9.1

Version 9.2.0 keeps the supported Newznab API and existing volume and
environment contract. It fixes authentication and credential handling,
restricted-user event delivery, duplicate indexer results and history cleanup.
Review the [9.2.0 release notes](https://github.com/theotherp/nzbhydra2/releases/tag/v9.2.0).

Before deployment, verify an isolated restore of the complete config volume
and private configuration with the previous image. Test the new image on a
separate restored copy, then verify login restrictions, indexer searches, client
downloads, history and statistics against their baseline. Version 9.2 also
refreshes CA trust and removes compromised or expired roots. Check each indexer
for TLS failures and verify its server supplies a valid certificate chain;
repair the server chain rather than disabling certificate verification. Keep custom clients
on the supported external API and retain the reverse proxy access policy.

## Selected 9.3.1 release

The [9.3.1 release](https://github.com/theotherp/nzbhydra2/releases/tag/v9.3.1)
fixes TorBox queue handling, default downloader categories and concurrent paginated
API searches. Retain the migration, backup and supported external API requirements
above when updating an older installation. Verify those downloader and API paths
against the restored configuration before deployment.
