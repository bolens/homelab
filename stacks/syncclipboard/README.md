# SyncClipboard

Private clipboard synchronization for Windows, macOS and Linux. The stack pins upstream v3.3.4 by immutable image digest. Clients exchange text, images and files through an authenticated server. Linux Wayland clients should install wl-clipboard and select its reader/writer.

## Prepare and deploy

Run `./prepare-stack.sh`, review `stack.env` and `appsettings.json` (copied from `appsettings.json.example`), and stage unique credentials into ignored `secrets.env` (the manual template is `secrets.env.example`). Preparation preserves existing files and never deploys. The service refuses empty or example credentials.

```sh
python3 stage-infisical-secrets.py --project-id PROJECT_ID --domain https://secrets.example.com/api --profile PROFILE --output secrets.env --refresh
docker compose config --quiet
docker compose pull
docker compose up -d
```

The optional `--refresh` explicitly replaces an existing credential cache. Infisical is authoritative; changing a secret does not rotate the running container or clients automatically. The helper captures CLI output, rejects invalid values, writes mode 0600 atomically, and never deploys or displays values. Keep the active username/password unchanged during ordinary image upgrades.

## Ingress

The portable base publishes no host ports and connects to `ingress-sensitive`. Review the private Caddy example and trust the chosen CA on each client. Use native application authentication; interactive browser SSO is incompatible with native clients.

For a local VM network without changing existing Caddy, explicitly opt into `docker-compose.private-tls.yml`. Copy `appsettings.private-tls.json.example` to `appsettings.private-tls.json` and provide `tls/server.pem` and `tls/server-key.pem`. The certificate must cover the chosen endpoint. Only the serving certificate and key are mounted; keep the CA signing key outside the container. Ensure the serving files are readable by the image runtime UID without making the private key world-readable (for example, a named POSIX ACL). Trust its public CA on clients; never disable certificate validation or distribute the signing/private keys. Set `SYNCCLIPBOARD_BIND_IP` to the chosen private interface address; the example defaults to loopback.

```sh
docker compose -f docker-compose.yml -f docker-compose.private-tls.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.private-tls.yml up -d
```

Docker publishing can bypass ordinary host firewall input rules. Bind explicitly, apply the host's forwarding policy as needed, and verify intended client access and unintended listener absence. Do not publish on all interfaces or configure public ingress for clipboard contents. The TLS override changes the container endpoint to HTTPS; do not simultaneously use the HTTP Caddy example against it.

## Runtime and data

The image's default container user runs with all capabilities dropped, no new privileges, a read-only root filesystem, resource limits, and a size-limited temporary filesystem. Only the data volume is writable persistently. The entrypoint validates credentials and executes the upstream server; no host socket or privileged access is provided.

The health check establishes TCP readiness. Verify application behavior separately: TLS validation must succeed, unauthenticated requests must return 401, and authenticated clipboard transfers must work.

The server can read synchronized content. TLS encrypts transport; this is not end-to-end encryption. Clients default to history disabled. Server retention is capped at one visible record and ten minutes, with protection for tagged/titled entries disabled. SQLite and temporary files remain sensitive; do not treat record retention as guaranteed forensic erasure. Do not use this service as durable storage. Bulk VM file sharing remains a separate SMB service.

## Updates, recovery and rollback

Before updating an existing deployment, follow the repository's Restic backup and isolated-restore workflow for the data volume and operator configuration. Preserve credentials and the previous image digest. Verify database integrity and original records after upgrading. For a fresh installation there is no pre-existing application-data baseline.

To roll back a failed fresh rollout, stop only this Compose service, restore the previous clipboard integration on clients, and retain its volume for inspection. Do not remove other networks, stacks or volumes. A prior image may require its matching database/configuration snapshot. Keep TLS material and Infisical access recoverable outside the public repository.

The optional `private-network-policy.sh` applies/removes a narrow Docker `DOCKER-USER` rule for the chosen published IPv4/port and permitted VM interface. A host-specific systemd unit may persist it after Docker starts. Install it explicitly under operational authorization; preparation never changes firewall policy. Remove only that rule/unit when rolling back the optional direct endpoint.
