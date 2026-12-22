# Hyphanet

Hyphanet 0.7.5 build 1507 with native FProxy; distinct from modern Freenet.

[Project](https://www.hyphanet.org) · [Documentation](https://www.hyphanet.org/pages/documentation.html) · [Source](https://github.com/hyphanet/fred)

## Prepare and deploy

Review all tracked configuration first. This stack targets Linux amd64. Its local image is built from pinned upstream artifacts and an immutable base image. No registry publication is assumed. `prepare-stack.sh` preserves existing configuration, synchronizes the generated `.env` mirror, and ensures the external network and named state volume. It never starts containers.

```sh
./prepare-stack.sh
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env build --pull=false
docker compose --env-file stack.env up -d --pull never
```

The image runs as UID/GID 65534, drops all capabilities, uses a read-only root filesystem and writes native state only under `/data` in `hyphanet-data`. The volume must retain that ownership. Relative CPU shares 128 and block I/O weight 100 favor foreground tasks under contention. Memory, process count and local logs are bounded. Host administrative HTTP is loopback-only on 8888. Only the explicitly published peer transports may receive public traffic, subject to host/router firewall policy. Do not publish an administrative API on a wildcard host listener.

## Access and secrets

Protect the complete web origin with owner authentication and Cloudflare Access before enabling DNS or tunnel routing. The Caddy snippet requires a separately managed scoped Unix socket bridge to the host listener. It is a transport example, not a complete authentication deployment. Trusted containers can deliberately join `p2p-services` to use native application protocols. Joining that bridge grants network access to these services, so restrict membership. No Docker socket or host device is mounted.

Escrow every generated identity, private key, native credential and secret environment value in Infisical with exact readback. Keep restricted local startup files so vault downtime does not prevent boot or recovery. Examples contain no credentials. Owner login is provided by the external identity provider. Record unavailable login values as `__USER_TO_FILL__`, never hashes presented as passwords.

## Updates and recovery

Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md). Record image IDs, configuration and identity before changes. Quiesce only the affected writers and back up identity, configuration, databases, caches and operational state using the existing Restic repository. Verify the actual snapshot and isolated restore, including database readability where applicable. Stored content and completed downloads remain in place and are checked by inventory and hashes rather than copied into ad hoc backup trees. Never delete the state volume during normal replacement.

Review upstream release/security notes before deliberately changing artifact or image pins. Build and test the candidate without exposing admin APIs. Verify identity persistence, real peer connectivity, protocol behavior, protected web access and denied mutation paths on status-only frontends. On failure stop the affected new writer and restore the verified compatible app data and prior image. Keep recovery receipts and normal snapshot retention, then remove only completed-operation scratch material.

## Native protocols

The native FProxy UI on 8888 retains its setup wizard, configuration and browsing. Opennet UDP 12345 and optional darknet UDP 9481 are distinct from modern Freenet. FCP 9482 is available only within the trusted bridge. Its access allowlist defaults to the documented existing bridge subnet and must be adjusted deliberately for another installation. Complete the native wizard through the protected web panel. State, plugins and downloads remain persistent. The image uses the stable build 1507 Debian artifact and a Java heap ceiling of 512 MiB. Disable in-app binary updates because upgrades belong to the reviewed image build.

The container-local `/tmp` tmpfs permits executable mappings because bundled JNA extracts its native library there. It remains bounded, nodev and nosuid; the persistent root filesystem stays read-only.

The JVM sees two processors to limit background GC/concurrency overhead without a container CPU quota. Hyphanet has a 512-thread ceiling because its native blocking-I/O workers exceeded a generic 128-thread limit during bootstrap. That limit preserves the full native UI and protocol workers while memory and relative CPU/I/O priority remain bounded.

A small-datastore notice is expected for this low-storage profile. The missing Java service-wrapper notice is also expected: Docker supervises the foreground JVM and restarts it after exit. Use Compose or the container manager for lifecycle operations. Native image updates remain disabled in favor of reviewed container builds.
