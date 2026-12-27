# Yggdrasil status

A small read-only web view for an existing native [Yggdrasil router](https://yggdrasil-network.github.io). The router remains native because it provides the host TUN interface and routes. Moving that router to Docker would require host networking, `/dev/net/tun` and NET_ADMIN, with little isolation benefit.

## Setup

Verify the native Unix admin socket and group. Set `YGGDRASIL_SOCKET_PATH` and `YGGDRASIL_SOCKET_GID` in `stack.env`; no secret values belong in that file. The frontend runs as nobody with the existing socket group, all capabilities dropped and a read-only filesystem. Do not widen native socket permissions.

```sh
./prepare-stack.sh
docker compose --env-file stack.env config --quiet
# Pull the pinned official Python image, then:
docker compose --env-file stack.env up -d --pull never
```

The host HTTP listener is loopback-only on 8787. Put it behind owner authentication and Cloudflare Access for public hostname use. The Caddy snippet needs a separately scoped Unix socket bridge and owner policy; it is not a complete public ingress configuration. Do not expose the native admin socket as an arbitrary HTTP API.

Only fixed getself/getpeers requests are sent to the native socket. Returned fields exclude keys and peer connection URIs; POST and arbitrary paths are rejected. The browser renders values as text, with no third-party assets. It refreshes every 30 seconds while visible. A compromised frontend process would still inherit socket access, so treat the image/code and socket mount as a management trust boundary. Restrict container membership and never mount other host state or the Docker socket.

## Secrets, recovery and updates

Store the native Yggdrasil private key and configuration in Infisical with exact readback. Retain restricted native startup files and independent Restic recovery; the frontend has no credential env vars and does not need the vault to start. Follow [Backup and recovery](../../documents/BACKUP-AND-RECOVERY.md) before changing native routing configuration. Updating or stopping this frontend does not stop the native router. Verify router identity, routes, peer count, protected hostname and denied mutation routes after changes.
