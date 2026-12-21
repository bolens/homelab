# Marreta

Article reader with publisher rules, caching and an administration panel. This stack provides a private Lightpanda browser and protects the entire reader with Authentik through Caddy. Results depend on the publisher and do not guarantee access to hard-paywalled articles.

**GitHub:** https://github.com/manualdousuario/marreta
**Docs:** https://github.com/manualdousuario/marreta#readme
**Container registry:** https://github.com/manualdousuario/marreta/pkgs/container/marreta

## Prerequisites

- Docker Compose 2.30 or later for raw env-file delivery.
- External `ingress-public` network and Caddy. Caddy must also reach Authentik on its existing `ingress-sensitive` network.
- Authentik single-application forward auth with the exact HTTPS external origin, application policy restricted to trusted operators, and provider membership in the embedded outpost.
- Infisical access to store and retrieve the two secrets described below.

The private Lightpanda service speaks CDP over WebSocket. The [shared FlareSolverr stack](../flaresolverr/README.md) exposes an incompatible HTTP challenge API and cannot replace it. Neither the browser nor the application publishes a host port. The browser only joins its project bridge and needs outbound access to fetch pages.

## Prepare and settings

Run `./prepare-stack.sh`. It copies missing example files, creates a mode-0600 secret template, ensures the external ingress network and refreshes the generated `.env` mirror from settings. It does not generate secrets, overwrite existing runtime files or start containers. Replace the secret placeholders before deployment.

| File | Ownership |
| --- | --- |
| `stack.env` | Public application settings copied from `stack.env.example` |
| `stack.env.secrets` | Private raw env file staged from Infisical, appended after settings |
| `.env` | Generated settings mirror, never maintain independently |
| `caddy_snippet.conf` | Private hostname and whole-site Authentik ingress |
| `marreta_storage` | Compose-managed volume at `/var/www/html/storage/app` |

Set `APP_URL` to the exact HTTPS origin and `ADMIN_EMAIL` to the intended local administrator. The example selects English. Keep `APP_DEBUG=false` and the private `BROWSER_WS_ENDPOINT` unchanged unless reviewing a compatible browser change.

### Secrets from Infisical

In a dedicated project or appropriately scoped folder/environment, store:

- `APP_KEY`: Laravel key with `base64:` prefix encoding 32 cryptographically random bytes. Preserve it with backups.
- `ADMIN_PASSWORD`: unique random password for the bootstrap administrator.

Retrieve only those keys through an authenticated Infisical CLI/API session into a fresh private candidate file using the shape in `stack.env.secrets.example`. Use a mode-0700 directory and mode-0600 files. Verify both keys are present, the Laravel key decodes to 32 bytes, and a read-back equals the stored values without printing them. Then atomically install the file as `stack.env.secrets`. Do not store identity bootstrap credentials in the application env file or pass secrets on command lines.

Raw format preserves `$`, `#` and quotes literally. The required secret file is independent of Compose interpolation. Never `source` it or use an empty failed export to replace it. The running container and staged file continue working if Infisical is unavailable. Secret fetching and rotation are explicit operations, not startup dependencies.

Marreta seeds a missing admin account and preserves an existing one. Changing `ADMIN_PASSWORD` in the env file does not reset an existing account password. Use the app's supported administration workflow for a later password change.

## Ingress and SSO

The pinned release has no native OIDC/SAML. Authentik protects all reader, fetch, asset and admin paths through Caddy. Marreta's `/admin` still requires its local login after SSO. Outpost callbacks are routed before forward auth, with no other auth bypass. Configure the provider, restrict its users, and attach it to the embedded outpost before enabling the hostname.

Replace placeholders in `caddy_snippet.conf`. Optional Cloudflare Tunnel routes point at `http://caddy:80` with matching proxied DNS. Both origin HTTP and direct HTTPS preserve the external scheme/host and use the same auth policy. Validate Caddy before a graceful reload.

Only permit trusted operators. Marreta can fetch supplied URLs from its networks. Domain blocklists use exact hostnames and do not establish private-IP, subdomain or redirect isolation. Cached pages can contain sensitive article content and URLs. Upstream target fetching also disables certificate verification in some paths, so do not use it for authenticated private sites or sensitive links.

Keep forward auth's default path-only `X-Forwarded-Uri`. The embedded outpost combines it with the forwarded HTTPS scheme and hostname. Sending an absolute URL there produces a malformed return URL after login.

## Deploy and verify

```bash
docker compose --env-file stack.env config --quiet
docker compose --env-file stack.env pull marreta marreta-browser
docker compose --env-file stack.env up -d --no-build --pull never
docker compose ps
```

Health is `/up` on container port 8080. Verify the private browser from the app:

```bash
docker compose exec marreta curl -fsS http://marreta-browser:9222/json/version
```

This checks CDP discovery. Also retrieve a controlled public article using the actual reader and verify `/admin` login. The WebSocket URL needs its trailing `/` for the PHP client. Lightpanda accepts the PHP library's exact `http://127.0.0.1` Origin, without a wildcard origin allowance. The browser advertises its Docker service hostname for CDP Host validation. The stable browser release is digest-pinned and must be tested with the pinned application when upgrading either component.

Anonymous requests to the reader, fetching endpoints and admin must redirect to Authentik or be denied. After SSO, the intended application must load. The health endpoint is also protected through public ingress; probe it internally for app-only health.

## Pinned compatibility patch

The image extends upstream 3.0.5 with guarded compatibility changes. The first change is to remove the redundant `CURLOPT_NOBODY` option from the preliminary HEAD request. Bundled Guzzle rejects that option and returns a zero status through Marreta's catch handler, preventing ordinary URLs from being fetched. The HTTP `head()` method remains unchanged.

The Docker build reproduces the failure with the original method against a local HTTP fixture, then verifies the patched method using the same bundled Guzzle. The build fails if the exact upstream patch target changes. Its allowlisted context excludes settings, staged secrets and runtime data. The default is the qualified published recipe image. `MARRETA_IMAGE` selects another image without changing the secret file; use an explicit local tag for local builds.

Publisher strategy preference now leads a deduplicated fallback cascade. A failed or empty preferred strategy allows the remaining available cURL, archive and browser strategies to run once each. Build fixtures cover preferred success, archive failure, empty content, unknown preference, unavailable browser and exhausted retrieval. Exhausted retrieval returns a readable explanation without disclosing URLs or raw exception details. English HTTP errors explain publisher blocks, subscription requirements and unavailable archives.

## Persistence, updates and recovery

SQLite, cached pages and settings live in `marreta_storage`. Framework caches also write to the image's application directories, so this contract does not impose a read-only root filesystem. No privileged mode, Docker socket, host networking or GPU is required.

Before an upgrade or existing deployment change:

1. Record image IDs, configuration, volume identity, database table counts and cached-file baseline privately.
2. Quiesce only Marreta. Back up its entire volume, settings, staged secrets and ingress. Keep the existing APP_KEY with the database.
3. Restore into isolated storage, verify file hashes and SQLite `PRAGMA integrity_check`, and compare relevant records before proceeding.
4. Apply the pinned change, then verify `/up`, reader/browser/admin behavior, records and files against baseline.
5. If data checks fail, stop the changed application and restore the verified state using its prior compatible image/configuration. Verify recovery before resuming.
6. Remove only operation-created temporary backup/restore copies after successful proof. Preserve normal backups and retention policies.

Do not use `down -v` for routine updates. The 2.x-to-3.x transition is an upstream rewrite with no in-place migration, so do not attach old 2.x data without a separate migration plan.

## Troubleshooting

- `CONTENT_ERROR` for a short page can be expected: upstream rejects fetched HTML smaller than 5120 bytes. Use an article-sized test page.
- Browser handshake errors: retain the trailing WebSocket slash, advertised service host and exact PHP Origin allowance. A successful `/json/version` response alone does not prove navigation works.
- `HTTP_ERROR` on ordinary URLs: confirm the qualified patched image was selected, then inspect application diagnostics privately.

For host-level destination restrictions and persistent static endpoint ownership, follow [reader egress](../../documents/READER-EGRESS.md). Verify actual network denial after every deployment.

## Published recipe image

The stack defaults to the qualified `ghcr.io/bolens/homelab-marreta:3.0.5-homelab.1@sha256:21b60c74aa4c3ba02ee4a9856cc1aa2d9ab770c2d326eb29d9b2a80fdec057f9` image.
`MARRETA_IMAGE` in `stack.env` selects another image; re-run preparation to
refresh the generated `.env` mirror. Back up and restore-verify app data before
recreation. Keep mounted libraries and downloads outside routine image-update
backups, restore drills and verification. Preserve their mount definitions.

Pull the selected image before using `up --no-build --pull never`. Local builds
remain available with an explicit local image selector (for example
`MARRETA_IMAGE=homelab/marreta:local`); a digest-pinned published reference is
not a build output tag.
