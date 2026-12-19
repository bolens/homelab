# i2p

Persistent i2p node using the upstream image, pinned to an immutable Linux amd64 manifest. Select and verify a matching platform digest before deploying on another architecture.

[Project](https://i2p.net) · [Documentation](https://github.com/i2p/i2p.i2p) · [Source](https://github.com/i2p/i2p.i2p)

## Prepare and deploy

Read `stack.env.example`, `docker-compose.yml`, and the upstream configuration reference. Create or select the existing application directory only after verifying its filesystem/mount. Set the numeric UID/GID to its owner. Preparation refuses missing state directories, preserves existing config and never starts containers.

```sh
./prepare-stack.sh
# Review stack.env and existing native settings, then rerun preparation.
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env up -d --pull never
```

Pull the reviewed immutable image before deployment. Do not run native and container writers against the same state. Existing data is bind-mounted with `create_host_path: false`; container replacement does not recreate the node. Host console/API ports remain loopback-only. Internet peer transport ports are deliberately public, subject to host/router firewall policy.

## Private application access

Only explicitly trusted containers should join the external `p2p-services` bridge. It has egress for peer traffic and permits access to the node endpoints; joining it grants trust, including any unprotected admin API. Attach a selected consumer in its own Compose override, then use the service DNS name. Do not attach all stacks or publish admin ports on wildcard host addresses.

## Authentication and secrets

Keep native authentication and put the web panel behind an owner identity policy, including Cloudflare Access if publishing through a tunnel. The Caddy snippet is a transport example requiring operator authentication and a scoped socket bridge, not a complete public deployment.

These examples contain no environment secrets. Store all runtime environment credentials, native passwords and private node keys in Infisical before cutover. Stage required files locally with restrictive permissions for startup; do not require a working vault to boot the node or recover backups. Never put secret values in tracked env examples. Verify escrow by exact readback without printing values. Unknown plaintext login passwords use explicit `__USER_TO_FILL__` placeholders with fill-in instructions, not invented values or password hashes presented as logins.

## Resources and verification

CPU shares 128 and block I/O weight 100 favor foreground work during contention without a hard CPU or bandwidth cap. Memory remains bounded; log rotation is enabled. Relative I/O weighting depends on the host storage scheduler. Check the node identity, peer connectivity, configured tunnels/records, payload inventory, private consumer behavior and protected hostname access after startup. Health alone does not prove data preservation.

## Upgrade, backup and rollback

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Record binary/image version and configuration. Quiesce the affected writer; protect configuration, identities, databases, cache and operational metadata with the existing Restic repository. Verify actual snapshot paths and restore hashes/permissions and database readability. Hash stored content/downloads/contracts in place; do not clone payloads into recovery trees.

Review upstream release and schema notes, pull the new digest and change the pin deliberately. Never delete state volumes. On failure, stop the new writer, restore verified compatible metadata as needed and resume the prior native service/image. Original payloads remain in place. Preserve recovery receipts; remove only operation-owned disposable restores after verification. Keep native startup disabled or replace its controller with the container controller to prevent duplicate writers.

Bind the existing configuration directory to `/i2p/.i2p`, and existing I2PSnark payload directory to `/i2psnark`. The entrypoint remaps native UID/GID and updates installation paths/local service bindings. Preserve tunnel keys and payloads. Java starts at 128 MiB and can grow to its existing 512 MiB max heap. Consumers use `i2p:4444` HTTP proxy, `i2p:7656` SAM when enabled, and `i2p:7654` I2CP. Verify any custom tunnel absolute paths after migration.

For existing profiles, explicitly set `i2cp.tcp.bindAllInterfaces=true` in router.config while the writer is stopped; the upstream env updater can leave an absent I2CP property at its loopback default. This binds inside the private container network; host publication stays loopback. Preserve existing enabled SOCKS/CONNECT/IRC local access on 7659/7660/6668. SAM remains optional and should be enabled through the native client configuration only when needed.
