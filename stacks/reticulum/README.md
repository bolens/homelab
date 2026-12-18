# Reticulum

Reticulum routing and LXMF propagation with a read-only status page.

[Project](https://reticulum.network) · [Documentation](https://markqvist.github.io/Reticulum/manual/) · [Source](https://github.com/markqvist/Reticulum)

## Prepare and deploy

Review all tracked configuration first. This stack targets Linux amd64. Its local image is built from pinned upstream artifacts and an immutable base image. No registry publication is assumed. `prepare-stack.sh` preserves existing configuration, synchronizes the generated `.env` mirror, and ensures the external network and named state volume. It never starts containers.

```sh
./prepare-stack.sh
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env build --pull=false
docker compose --env-file stack.env up -d --pull never
```

The image runs as UID/GID 65534, drops all capabilities, uses a read-only root filesystem and writes native state only under `/data` in `reticulum-data`. The volume must retain that ownership. Relative CPU shares 128 and block I/O weight 100 favor foreground tasks under contention. Memory, process count and local logs are bounded. Host administrative HTTP is loopback-only on 8788. Only the explicitly published peer transports may receive public traffic, subject to host/router firewall policy. Do not publish an administrative API on a wildcard host listener.

## Access and secrets

Protect the complete web origin with owner authentication and Cloudflare Access before enabling DNS or tunnel routing. The Caddy snippet requires a separately managed scoped Unix socket bridge to the host listener. It is a transport example, not a complete authentication deployment. Trusted containers can deliberately join `p2p-services` to use native application protocols. Joining that bridge grants network access to these services, so restrict membership. No Docker socket or host device is mounted.

Escrow every generated identity, private key, native credential and secret environment value in Infisical with exact readback. Keep restricted local startup files so vault downtime does not prevent boot or recovery. Examples contain no credentials. Owner login is provided by the external identity provider. Record unavailable login values as `__USER_TO_FILL__`, never hashes presented as passwords.

## Updates and recovery

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Record image IDs, configuration and identity before changes. Quiesce only the affected writers and back up identity, configuration, databases, caches and operational state using the existing Restic repository. Verify the actual snapshot and isolated restore, including database readability where applicable. Stored content and completed downloads remain in place and are checked by inventory and hashes rather than copied into ad hoc backup trees. Never delete the state volume during normal replacement.

Review upstream release/security notes before deliberately changing artifact or image pins. Build and test the candidate without exposing admin APIs. Verify identity persistence, real peer connectivity, protocol behavior, protected web access and denied mutation paths on status-only frontends. On failure stop the affected new writer and restore the verified compatible app data and prior image. Keep recovery receipts and normal snapshot retention, then remove only completed-operation scratch material.

## Native protocols

Reticulum 1.6.0 and LXMF 1.3.0 run their canonical daemons with persistent independent identities. A public TCP interface connects to the community-directory TCP transport peer. LXMF propagation is enabled with a 256 MB message-store limit. Add trusted interfaces through `/data/reticulum/config`; trusted containers can connect to the native TCP interface at `reticulum:4242`. Shared-instance RPC remains local and is not published on the host. The status endpoint runs fixed `rnstatus --json` and selects counters only. It never executes a browser-supplied command. The RPC key and identities remain private.
