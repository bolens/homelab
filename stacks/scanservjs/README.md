# scanservjs

Browser-based scanning through SANE. The user interface and scan output are private. Cloudflare Access authenticates users before the tunnel forwards requests to Caddy.

1. Run `./prepare-stack.sh`. For a network scanner, set `AIRSCAN_DEVICES` with the supported device's explicit eSCL or WSD endpoint. Use a scoped local device override only for an authorized USB scanner.
2. Run `docker compose --env-file stack.env up -d`. The container listens on port 8080 on `ingress-sensitive`.
3. Create a Cloudflare Access application for the scanner hostname and attach the existing owner policy. Require JWT validation in the tunnel origin settings for that application audience. Replace the documentation address in the Caddy snippet with each connector’s exact address on the edge network. Update these entries if a connector is recreated with a new address. Caddy accepts requests from those peers with an Access assertion and strips the assertion before proxying. Verify that anonymous HTTPS requests reach the Access login and that direct origin requests from the Docker host return 403, including requests carrying an invalid assertion.
4. Verify device enumeration and a test scan. Download the PDF and upload it to Paperless using the intended account. Configure an explicit, owner-specific consume destination before enabling any direct export. Back up scan output only while it represents the primary copy.

An Authentik forward-auth guard can replace Cloudflare Access. Put the guard
first inside `route` on both the tunnel and private sites, remove the
`Cf-Access-Jwt-Assertion` and connector-address matchers, and remove the
tunnel's JWT validation for this hostname before bypassing Access. Otherwise
every request receives 403. See
[Retiring Cloudflare Access behind the guard](../../documents/NETBIRD-SPLIT-DNS-ROLLOUT.md#retiring-cloudflare-access-behind-the-guard).

[scanservjs Docker documentation](https://sbs20.github.io/scanservjs/docs/02-docker.html) · [Paperless scanner imports](../paperless-ngx/README.md#import-ownership)
