# Ladder

Article-fetching web proxy with a URL form and publisher-specific rules. This stack reuses the shared FlareSolverr service and protects every browser and API path with Authentik through Caddy. Publisher coverage varies, and content withheld by a hard paywall may remain unavailable.

**GitHub:** https://github.com/everywall/ladder
**Docs:** https://github.com/everywall/ladder#readme
**Container registry:** https://github.com/everywall/ladder/pkgs/container/ladder

## Prerequisites

- Docker Compose and the external `ingress-sensitive` network.
- The [shared FlareSolverr stack](../flaresolverr/README.md) on that network. There is no solver sidecar or cross-project `depends_on`.
- Caddy and Authentik, both reachable on `ingress-sensitive`.
- An Authentik proxy provider in **Forward auth (single application)** mode for the exact HTTPS origin, attached to the existing embedded outpost. Create its application and restrict access to trusted operators. A missing provider must deny access rather than bypass authentication.

Neither Ladder nor Marreta supports native OIDC/SAML in the pinned releases. Proxy SSO protects entry into Ladder. Only permit trusted users: Ladder fetches their chosen URLs from its container network. Its domain allowlist does not prevent redirects, private-IP access or hostname-prefix matches. `ingress-sensitive` membership is deliberate reuse of the existing solver network and gives access to other peers on that network. Do not grant arbitrary public users access.

## Prepare and configure

Run `./prepare-stack.sh`. It copies missing settings, rules and Caddy examples, ensures the external network, and refreshes the generated `.env` mirror. Existing operator files survive. Preparation never starts containers or fetches upstream rules.

`stack.env.example` owns the settings. `FLARESOLVERR_HOST` points at the shared service. URL logging and rule exposure are disabled. No application env secret is needed when Authentik protects the entire site. If enabling optional upstream Basic Auth, store its `USERPASS` in Infisical and stage it privately rather than committing it.

`ruleset.yaml.example` starts with a valid empty rule list. Review and add publisher-specific rules before use. Setting the solver URL alone does not enable solving: a matching rule needs `useFlareSolverr: true`. The [upstream rules repository](https://github.com/everywall/ladder-rules) is a reference to review, not a file automatically executed at every startup. The guarded local build backports rendered solver HTML to v0.0.23. Page requests use the browser response directly, while static assets remain direct requests. Solver failure permits direct fallback, and publisher blocks can remain unavailable. Build-time fixtures verify no second target request occurs for a successful rendered page.

The rules bind mount is read-only and fails if its source is absent. The image runs as UID 65532, so the rules must be readable by that UID and parent directories traversable. Do not put secrets in this world-readable rules file.

## Ingress and SSO

Replace the example hostname in `caddy_snippet.conf` and register that same HTTPS origin in Authentik. Caddy routes outpost callbacks before forward auth, removes client-supplied identity headers, and gates the whole site. No unauthenticated LAN aliases are provided. Configure the optional Cloudflare Tunnel hostname to `http://caddy:80` and a proxied DNS record for that tunnel. The HTTP origin preserves the external HTTPS scheme and host.

Validate and gracefully reload Caddy only after the provider and access policy are ready. Public readers must see an authentication redirect or denial, never an open proxy.

Keep forward auth's default path-only `X-Forwarded-Uri`. The embedded outpost combines it with the forwarded HTTPS scheme and hostname. Sending an absolute URL there produces a malformed return URL after login.

## Deploy and verify

```bash
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env pull ladder
docker compose --env-file stack.env up -d --no-build --pull never
docker compose ps
```

The app listens on container port 8080 and publishes no host port. Probe `/` from Caddy or a monitoring client on the shared network. The upstream distroless image has no shell or curl, so it has no executable in-container healthcheck. Verify the URL form after SSO and submit a controlled public article URL. Verify anonymous root, `/api/` and `/raw/` requests cannot reach the app. Confirm FlareSolverr is healthy and resolves from the shared network before testing rules that use it.

## Backup, update and rollback

Back up the local rules, settings and ingress configuration privately. Restore copies into an isolated directory and compare bytes before changes. Pin the intended upstream image by digest, preserve rules and settings, then recreate only Ladder. Check its form, controlled retrieval and SSO denial again. Revert the image/configuration if these fail. There is no application database or data volume.

## Troubleshooting

- An Authentik error or redirect loop: verify exact external host, HTTPS scheme, provider mode and embedded-outpost assignment.
- Challenge failure: check the per-domain rule, shared solver reachability and upstream limitations. Do not create another solver instance by default.
- Rule edits are loaded at startup and require a scoped application restart. Preparation does not reload the app.

For host-level destination restrictions and persistent static endpoint ownership, follow [reader egress](../../documents/READER-EGRESS.md). Verify actual network denial after every deployment.

The pinned proxy handler can return HTTP 200 even when the upstream body is a robot block, login page or 404 page. Inspect returned content in article checks. The private publisher matrix should classify these separately from successful extraction.

## Published recipe image

The stack defaults to the qualified `ghcr.io/bolens/homelab-ladder:0.0.23-homelab.1@sha256:47b7d844527a9315f3fb57c6165323e0c322058b075063d1cb60cf71554e233b` image.
`LADDER_IMAGE` in `stack.env` selects another image; re-run preparation to
refresh the generated `.env` mirror. Back up and restore-verify app data before
recreation. Keep mounted libraries and downloads outside routine image-update
backups, restore drills and verification. Preserve their mount definitions.

Pull the selected image before using `up --no-build --pull never`. Local builds
remain available with an explicit local image selector (for example
`LADDER_IMAGE=homelab/ladder:local`); a digest-pinned published reference is
not a build output tag.
