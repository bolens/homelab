# Radicle

Public allowlisted repositories only; private imports disabled pending upstream protocol fix.

[Project](https://radicle.dev) · [Documentation](https://radicle.dev/guides/user) · [Source](https://github.com/radicle-dev/heartwood)

## Prepare and deploy

Review all tracked configuration first. This stack targets Linux amd64. Its local image is built from pinned upstream artifacts and an immutable base image. No registry publication is assumed. `prepare-stack.sh` preserves existing configuration, synchronizes the generated `.env` mirror, and ensures the external network and named state volume. It never starts containers.

```sh
./prepare-stack.sh
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env build --pull=false
# Complete the first-start identity setup below before this command.
docker compose --env-file stack.env up -d --pull never
```

The image runs as UID/GID 65534, drops all capabilities, uses a read-only root filesystem and writes native state only under `/data` in `radicle-data`. The volume must retain that ownership. Relative CPU shares 128 and block I/O weight 100 favor foreground tasks under contention. Memory, process count and local logs are bounded. Host administrative HTTP is loopback-only on 8790. Only the explicitly published peer transports may receive public traffic, subject to host/router firewall policy. Do not publish an administrative API on a wildcard host listener.

## Access and secrets

Protect the complete web origin with owner authentication and Cloudflare Access before enabling DNS or tunnel routing. The Caddy snippet requires a separately managed scoped Unix socket bridge to the host listener. It is a transport example, not a complete authentication deployment. Trusted containers can deliberately join `p2p-services` to use native application protocols. Joining that bridge grants network access to these services, so restrict membership. No Docker socket or host device is mounted.

Escrow every generated identity, private key, native credential and secret environment value in Infisical with exact readback. Keep restricted local startup files so vault downtime does not prevent boot or recovery. Examples contain no credentials. Owner login is provided by the external identity provider. Record unavailable login values as `__USER_TO_FILL__`, never hashes presented as passwords.

## Updates and recovery

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Record image IDs, configuration and identity before changes. Quiesce only the affected writers and back up identity, configuration, databases, caches and operational state using the existing Restic repository. Verify the actual snapshot and isolated restore, including database readability where applicable. Stored content and completed downloads remain in place and are checked by inventory and hashes rather than copied into ad hoc backup trees. Never delete the state volume during normal replacement.

Review upstream release/security notes before deliberately changing artifact or image pins. Build and test the candidate without exposing admin APIs. Verify identity persistence, real peer connectivity, protocol behavior, protected web access and denied mutation paths on status-only frontends. On failure stop the affected new writer and restore the verified compatible app data and prior image. Keep recovery receipts and normal snapshot retention, then remove only completed-operation scratch material.

## Repository admission

Initialize the encrypted identity before startup with a one-off container:

```sh
docker compose --env-file stack.env run --rm --no-deps --entrypoint rad radicle auth --alias personal-public
```

Use the native passphrase prompt. Securely stage the same passphrase in `/data/passphrase` inside the persistent volume, owned by UID/GID 65534 with mode 0600, and escrow both the key and passphrase. Do not put the passphrase in a command argument or tracked environment example. Retain the default block seeding policy. Import only an explicit, freshly verified public repository allowlist using clean canonical clones, never existing working directories with untracked state. Initialize each with `rad init --public --no-seed`, then explicitly seed only that approved RID. Pin the same approved RIDs under `web.pinned.repositories` in `/data/config.json` so the native node home page lists them. This stack intentionally has no automatic repository-discovery/import loop.

Private imports are disabled. [The upstream disclosure](https://radicle.dev/2026/09/23/disclosure-of-vulnerability-in-network-protocol) describes unresolved transport confidentiality and peer-authentication flaws in current 1.x releases. A VPN and peer allowlist do not supply an adequate workaround. The standard HTTP daemon also omits private repositories. Reevaluate only after a verified upstream protocol fix and effective restrictions.

The native node uses TCP 8776, while the privileged HTTP daemon stays at container loopback 8080. The upstream Explorer is built from a pinned source revision and served on 8790. Runtime configuration points it at the same owner-protected origin. Browser access is read-only, while native collaboration uses the CLI protocol.
