# Linkding – lightweight bookmark manager

[Linkding](https://linkding.link/) is a simple, self-hosted bookmark manager with tags, full-text search, and import (Netscape bookmarks, etc.). This stack runs Linkding behind Caddy. No host ports; access via Caddy.

**Website:** https://linkding.link/  
**Docs:** https://linkding.link/installation  
**GitHub:** https://github.com/sissbruecker/linkding  
**Docker image:** https://hub.docker.com/r/sissbruecker/linkding  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Optionally set `TZ`.
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Linkding listens on port `9090` inside the container.
   - Put it behind Caddy on the `ingress-public` network, e.g.:
     - `https://linkding.yourdomain.com` → `linkding:9090`
   - Create the administrator with `LD_SUPERUSER_NAME` and `LD_SUPERUSER_PASSWORD`, or the documented `manage.py createsuperuser` command. Public registration is disabled.

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `linkding:9090`)                                 |
| **Network** | `ingress-public` (dedicated Caddy-to-service ingress)                        |
| **Images**  | `sissbruecker/linkding:1.47.0`                                              |
| **Storage** | `linkding_data` (SQLite and uploads)                                        |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `linkding.yourdomain.com` → `linkding:9090` |

For optional env (e.g. `LD_HOST`, `LD_SERVER_PORT`, authentication), see [Linkding options](https://linkding.link/options/).

## Portainer

Add stack from this directory; ensure `stack.env` exists. No host ports; use Caddy to expose the service.

## Secrets and updates

For an administrator bootstrap account, supply `LD_SUPERUSER_NAME` and the existing `LD_SUPERUSER_PASSWORD` through the deployment environment. Keep credentials outside Git. If an external secrets manager supplies the password, stage a private local cache explicitly before deployment and preserve its value during image changes. Preparation does not fetch or rotate credentials.

The image is pinned to Linkding 1.47.0 with an immutable digest. Before updating, stop the writer and back up the complete `linkding_data` volume, settings and matching credentials. Restore to isolated storage, compare file content and metadata, and verify SQLite integrity and existing users, bookmarks, tags and archives. Rehearse the candidate in isolation, then verify application readiness and original records after recreation. If preservation fails, restore the verified volume and prior compatible image. Remove only temporary copies created for the verified operation.
