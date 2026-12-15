# EquiCloud

Private Equicord settings synchronization using the current Rust backend and a dedicated ScyllaDB database. [Equicord Cloud](https://equicord.org/cloud), [upstream source and setup](https://github.com/Equicord/Equicloud), [API image](https://github.com/Equicord/Equicloud/pkgs/container/equicloud).

## Configuration and preparation

Requires Linux amd64, Docker Compose 2.30+ for raw env files, an existing ingress network, and roughly 4 GiB available memory. The API and ScyllaDB images are pinned by digest; the database uses upstream's 2025.3.1 version with one CPU thread and 1 GiB working memory inside a 3 GiB container limit. This small personal deployment follows [ScyllaDB's constrained-container example](https://developers.scylladb.com/stable/getting-started/dynamodb/labs/simple-application.html); container headroom is required for reserved memory and startup tools. The service stores account authorization and settings in its own `scylla_data` volume.

1. Run `./prepare-stack.sh`. Set `SERVER_FQDN`, `EQUICLOUD_HOSTNAME`, and `EQUICLOUD_INGRESS_NETWORK` in `stack.env`. Re-run preparation to refresh the generated `.env` mirror. Existing `stack.env` and `caddy_snippet.conf` are preserved. Preparation never starts containers or fetches secrets.
2. Create a Discord application in the [Developer Portal](https://discord.com/developers/applications). Register exactly `https://discord-sync.example.com/v1/oauth/callback`, replacing the example origin with your own.
3. Create a dedicated Infisical project. In `prod:/`, store `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, and `DISCORD_ALLOWED_USER_IDS` (comma-separated numeric account IDs). Enable Developer Mode in Discord to copy your user ID. `secrets.env.example` documents the contract only.
4. Stage a fresh owner-only credential candidate, then install it as the accepted cache:

```sh
install -d -m 700 .secrets
python3 stage-infisical-secrets.py --domain https://secrets.example.com/api --profile PROFILE --project-id PROJECT_ID --output .secrets/equicloud.env.candidate
# For first installation; refuses to replace an accepted cache.
ln .secrets/equicloud.env.candidate .secrets/equicloud.env
rm .secrets/equicloud.env.candidate
```

The helper exports only those three keys, rejects missing, duplicate, unexpected or invalid values, and creates a new file at mode 0600. The directory must be owner-owned at mode 0700. It captures errors without displaying values and refuses existing destinations, including symlinks. The accepted raw env file preserves literal `$`, quotes and `#`; never source it as shell code. For refreshes, validate a candidate and coordinate any changed credentials with Discord before atomically replacing the accepted cache. A failed fetch cannot change the accepted file. Startup uses the cache without contacting Infisical.

## Ingress and deployment

The dedicated Caddy service listens on container port 8080 and joins the configured external ingress network. Route your TLS-terminating tunnel hostname to `http://equicloud-caddy:8080` on that network, preserving the original Host header. The supplied Caddy file is a complete dedicated configuration, not an import into an existing Caddyfile. No host ports are published. The database joins only its private internal network. The API has outbound HTTPS access for Discord through its frontend network.

```sh
docker compose config --quiet
docker compose pull
docker compose up -d
```

For a host whose automatic Docker address pools are exhausted, select two unused subnets after comparing Docker networks, LAN routes and VPN routes. Set `EQUICLOUD_FRONTEND_SUBNET` and `EQUICLOUD_DATABASE_SUBNET`, then append `-f docker-compose.yml -f docker-compose.ipam.yml` to every Compose command. The environment examples are illustrative and must be checked on the destination host. Preparation does not enable this override or alter the Docker daemon address pools.

The public example does not itself configure a public hostname. Do not publish the plain HTTP origin directly. Native Discord OAuth and `DISCORD_ALLOWED_USER_IDS` enforce access; `DISCORD_ALLOW_ALL_USERS` is explicitly false. An empty allowlist refuses OAuth. Avoid a second interactive proxy login in front of native clients. CORS allows only stable, canary and PTB Discord web origins; add exact origins if a verified client needs them. Metrics are disabled. Proxy-header trust remains disabled, so rate limits share the proxy's source IP for this small personal server.

The API uses upstream's unprivileged user, a read-only root, dropped capabilities and no-new-privileges. Caddy uses the same restrictions with temporary writable data/config. Scylla retains upstream's startup user and default capabilities for data ownership and database initialization; it has no privileged mode, host network, devices or Docker socket. Resource limits bound all three services. Do not apply read-only-root or arbitrary UID overrides to Scylla without verifying its initialization contract.

## Verify and connect clients

- `https://discord-sync.example.com/health` must return `{"status":"ok"}`; this queries the database. Both API and proxy health checks use it.
- `/v1/oauth/settings` must report the intended client ID and exact HTTPS callback. Anonymous `/v2/manifest` requests must be rejected.
- Confirm the three containers publish no host ports, and Scylla is attached only to the internal database network. Test CORS from a Discord origin and an unapproved origin.
- In Equicord settings → Cloud, set the backend URL to your HTTPS origin, enable Cloud Integrations, authorize with the allowed Discord account, then enable settings sync. Verify a disposable setting on a second client. Server health alone does not establish successful client authorization or sync.

## Backups, updates and recovery

For a fresh installation there is no previous app-data baseline. Before later updates, record accepted images, configuration and native account/settings counts. Stop only this stack's API and Scylla writers, back up its complete database volume plus deployment configuration and credential cache using the existing Restic repository, and verify an isolated restore, permissions and database readability before proceeding. Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). An online filesystem copy is not a consistent Scylla backup. Do not copy media or create a replacement Restic repository.

After updating, compare account and settings records and repeat OAuth and client sync checks. On data failure stop the writer and restore the verified snapshot with compatible prior images/configuration. Retain the recovery point. Failed fresh deployments can be stopped with `docker compose stop`; preserve the database volume and remove only the new tunnel route. Never delete shared networks or use volume-removing teardown as routine rollback. Remove disposable restore and staging material after acceptance; retain the accepted credential cache and compact receipts.

## Troubleshooting

A healthy proxy alone is insufficient: check database-backed `/health` and the actual hostname route. If OAuth fails, compare its registered redirect URI, public `SERVER_FQDN`, client ID/secret and allowed account IDs privately. Missing allowlists fail closed. For cross-origin errors, verify the actual Discord origin instead of allowing `*`. For Scylla startup failures, check memory and storage before changing limits or touching the data volume.
