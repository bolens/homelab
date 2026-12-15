# MobSF

[Mobile Security Framework](https://github.com/MobSF/Mobile-Security-Framework-MobSF)
provides static analysis and reporting for mobile applications. This stack runs the
official MobSF 4.6.6 image with local authentication and no published host port.

## Deploy

1. Run `./prepare-stack.sh`. It prepares private env and Caddy files and
   ensures the external `ingress-sensitive` network exists.
2. Store the account in the MobSF Infisical project at `prod:/`. Populate
   `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD` and `MOBSF_API_KEY` in the mode-0600
   `stack.env` cache. Use the accepted live credentials for a migration.
   Keep the cache available for offline recreation. Changing these bootstrap
   variables does not change an existing database account.
3. Run `docker compose --env-file stack.env config --quiet`, then
   `docker compose --env-file stack.env up -d`. Check the container health and
   sign in with the configured account.
4. To publish MobSF, create a Cloudflare Access application scoped to the
   MobSF hostname and allow only its intended operators. Add the hostname to
   the tunnel, require its Access JWT in the connector, and send traffic to
   `http://caddy:80`. Replace the placeholder hostname and connector address
   in the Caddy snippet, validate the full configuration, then reload Caddy.
   Recheck the source address if the connector is recreated.

## State and migration

The `mobsf_data` volume holds the SQLite database, application keys and config,
uploads, reports and analysis data at `/home/mobsf/.MobSF`. Protect these
files as private application data. Use a consistent database snapshot and
verify an isolated restore before upgrades or state changes.

When migrating, stop writers before copying into a fresh Docker volume.
Preserve file contents and modes, and give the volume to the image's MobSF
user (UID and GID 9901). Compare files and SQLite records before starting
the new copy. Keep the old deployment and state available until the Docker
login and ingress checks pass.

The health check uses `/login/` on port 8000. An unauthenticated public
request should reach Cloudflare Access. Check the MobSF page and login from
an authorized client to prove the upstream works.
