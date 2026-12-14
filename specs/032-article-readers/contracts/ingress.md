# Ingress and environment contracts

| Client | Destination | Expected result |
| --- | --- | --- |
| Anonymous public HTTP(S) | Either reader hostname, all reader/fetch/admin paths | Authentication redirect or denial, never article content |
| Authorized identity | Reader hostname after Authentik login | Intended reader UI |
| Caddy | ladder:8080 or marreta:8080 | HTTP/1.1 application response |
| Ladder | shared flaresolverr:8191 | Existing HTTP challenge API |
| Marreta | marreta-browser:9222 on private bridge | CDP browser connection |
| Public client | Browser or reader host port | No published application/browser port |

Outpost callbacks under `/outpost.goauthentik.io/*` route to the embedded outpost before forward auth. Both HTTP tunnel origins and direct HTTPS use the same auth route and preserve the external HTTPS host. Remove untrusted identity headers before authentication. No catch-all auth bypass for fetching, assets, or admin.

Settings are in stack.env. Marreta secrets are delivered by required `stack.env.secrets` using Compose raw env-file format. Preparation copies the placeholder template only when absent and never fetches or rotates secrets. The secret source of truth remains Infisical.

The embedded outpost expects a path-only `X-Forwarded-Uri` from Caddy forward auth. Keep its default value and forward the external scheme/host separately. Verify the complete browser login round trip, not only an initial authentication redirect.
