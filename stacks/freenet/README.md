# freenet

Persistent freenet node using the upstream image, pinned to an immutable Linux amd64 manifest. Select and verify a matching platform digest before deploying on another architecture.

[Project](https://freenet.org) · [Documentation](https://freenet.org/quickstart/docker/) · [Source](https://github.com/freenet/freenet-core)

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

Host networking preserves UDP hole punching and public address discovery. The privileged API stays on loopback. This exception does not grant other containers access: use a separately admitted, authenticated relay or a narrowly mounted Unix socket bridge when required. Do not bind this API to all host interfaces.

## Authentication and secrets

Keep native authentication and put the web panel behind an owner identity policy, including Cloudflare Access if publishing through a tunnel. The Caddy snippet is a transport example requiring operator authentication and a scoped socket bridge, not a complete public deployment.

These examples contain no environment secrets. Store all runtime environment credentials, native passwords and private node keys in Infisical before cutover. Stage required files locally with restrictive permissions for startup; do not require a working vault to boot the node or recover backups. Never put secret values in tracked env examples. Verify escrow by exact readback without printing values. Unknown plaintext login passwords use explicit `__USER_TO_FILL__` placeholders with fill-in instructions, not invented values or password hashes presented as logins.

## Resources and verification

CPU shares 128 and block I/O weight 100 favor foreground work during contention without a hard CPU or bandwidth cap. Memory remains bounded; log rotation is enabled. Relative I/O weighting depends on the host storage scheduler. Check the node identity, peer connectivity, configured tunnels/records, payload inventory, private consumer behavior and protected hostname access after startup. Health alone does not prove data preservation.

## Upgrade, backup and rollback

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Record binary/image version and configuration. Quiesce the affected writer; protect configuration, identities, databases, cache and operational metadata with the existing Restic repository. Verify actual snapshot paths and restore hashes/permissions and database readability. Hash stored content/downloads/contracts in place; do not clone payloads into recovery trees.

Review upstream release and schema notes, pull the new digest and change the pin deliberately. Never delete state volumes. On failure, stop the new writer, restore verified compatible metadata as needed and resume the prior native service/image. Original payloads remain in place. Preserve recovery receipts; remove only operation-owned disposable restores after verification. Keep native startup disabled or replace its controller with the container controller to prevent duplicate writers.

Map the existing service HOME to `/data`; update absolute config paths from the native HOME prefix to `/data` under a verified rollback point. Set `FREENET_BIN_DIR=/data/container-bin` so the official image seeds its compatible binary separately from the retained native executable. Upstream supervises signed self-updates on that persistent path, so record the actual running version separately from the pinned base image. Keep auto-update enabled on the public network. Persist all node keys, delegates, contracts, databases and supervisor state.

## Dashboard paint compatibility

The small `freenet-dashboard` companion serves only the root dashboard on host loopback 7510, removing blur filters/decorative fixed backgrounds and using a single body scrolling area to avoid WebKit viewport painting failures. Route only `/` through this listener; all native API, WebSocket and application routes continue to 7509. It fetches the live native HTML on each request and inserts a fixed CSS block; upstream content is never evaluated as a server template. The signed Freenet binary and updater remain unchanged. A document without a single closing head is refused rather than accidentally altering non-HTML data. Both services explicitly use host networking, drop capabilities and have low relative CPU priority. The companion has no state, secrets or native admin socket.
