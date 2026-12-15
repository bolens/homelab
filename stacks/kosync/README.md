# KOReader Sync

Private reading-position synchronization for KOReader devices using the official
[koreader-sync-server](https://github.com/koreader/koreader-sync-server).
It stores account authentication keys and document hashes/positions, rather than
books, highlights or annotations. Redis persistence is included in the image.

## Prepare and deploy

Run `./prepare-stack.sh`, review `stack.env`, and replace the example hostname and
source allowlist in `caddy_snippet.conf`. The image is pinned by release and digest.
Compose publishes no host ports; Caddy reaches the HTTP API on port 17200 through
`ingress-public`. Keep the hostname private through your VPN/split DNS. Use a
publicly trusted TLS certificate so native readers can validate it. For optional
Cloudflare Tunnel access, explicitly enable the HTTP origin route in the example
and add its DNS/ingress mapping. Keep origin access limited to the trusted tunnel
network. Native account authentication protects progress data; do not add an
interactive SSO gate in front of this API.

Deploy with `docker compose up -d`. Registration remains disabled, including on
first launch. Provision an account through a trusted administrative channel:
compute the same client-derived password key KOReader uses (MD5 of the password),
then use `redis-cli -n 1 SETNX user:<username>:key <derived-key>` inside this new server.
Verify it with authenticated `GET /users/auth`; never replace an existing key as
part of preparation. Keep the password and server URL in your secret manager;
`KOSYNC_USERNAME`, `KOSYNC_PASSWORD` and `KOSYNC_SERVER_URL` are suggested key names,
not container environment variables. Do not paste keys into shared terminal logs.
The server's Redis format and client protocol are documented upstream. Runtime
provisioning is deliberately separate from the non-mutating preparation wrapper.

In KOReader, open **Progress sync**, set the custom server HTTPS URL, and log in.
Use the same account on your other readers. This service synchronizes reading
position only; transfer books through OPDS, Calibre or LocalSend.

## Verification and maintenance

The image's health check calls its loopback HTTPS `/healthcheck` endpoint. Through
Caddy, use `/healthcheck` with `Accept: application/vnd.koreader.v1+json` and expect
`{"state":"OK"}`. Verify valid credentials work, invalid credentials fail, and
`POST /users/create` is refused. Test progress push and pull on a disposable
document hash and delete the fixture after checking it. An external request from
outside the configured source allowlist must fail.

Back up `kosync_redis_data` with Redis persistence flushed (`redis-cli SAVE`) or
while the service is stopped. Include the managed Compose/ingress inputs in the
existing encrypted backup owner. Restore to an isolated volume with the matching
image, check Redis health and authenticated progress, then remove the isolated
fixture. To roll back a first deployment, stop/remove only this project and its
Caddy snippet; retain its data volume until recovery has been verified. Upgrades
must preserve the Redis data and the registration-disabled setting.

The bundled process supervisor starts Redis and OpenResty, so the upstream image
runs as root within the container. It receives no host network, published ports,
Docker socket, privileged mode or host bind mounts. Memory, CPU, PID and log
limits are set in Compose. Keep application and database state out of Git.
