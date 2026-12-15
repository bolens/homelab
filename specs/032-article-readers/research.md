# Research: Article readers

## Release and runtime decisions

- Decision: Pin Ladder v0.0.23 and Marreta 3.0.5 by manifest digest. Rationale: verified upstream release images for both architectures. Alternatives: floating latest would make evaluation non-reproducible.
- Decision: Reuse the running shared FlareSolverr through an existing common network. Rationale: Ladder supports `FLARESOLVERR_HOST` and per-domain `useFlareSolverr`; no duplicate solver is needed. v0.0.23 refetches with solved cookies rather than returning browser HTML.
- Decision: Give Marreta its own pinned Lightpanda CDP sidecar. Rationale: `BROWSER_WS_ENDPOINT` uses a different protocol from FlareSolverr's HTTP API. Alternative: pointing it at the shared solver is incompatible.
- Decision: Authentik single-application forward auth gates every reader path. Rationale: neither release provides native OIDC/SAML. Marreta's admin login remains separate.
- Decision: Put APP_KEY and ADMIN_PASSWORD in Infisical, delivering only a private local raw env file to Marreta. Rationale: keys survive recreation and secret-manager outages; preparation never generates or replaces them.
- Decision: Restrict deployment to trusted operator access. Rationale: proxy URL validation is not a complete private-network/redirect isolation boundary. Domain rules are not an SSRF guarantee.

## Sources inspected 2026-11-05

- [Ladder release/source](https://github.com/everywall/ladder/tree/v0.0.23)
- [Marreta release/source](https://github.com/manualdousuario/marreta/tree/3.0.5)
- [Marreta Compose](https://github.com/manualdousuario/marreta/blob/main/compose.yml)
- [Lightpanda releases](https://github.com/lightpanda-io/browser/releases)
- [Authentik Caddy forward auth](https://docs.goauthentik.io/add-secure-apps/providers/proxy/server_caddy/)
- [Infisical Universal Auth](https://infisical.com/docs/documentation/platform/identities/universal-auth)

Ladder is distroless and has no curl/shell healthcheck; probe its root from Caddy or a network client. Marreta provides native `/up` health. Lightpanda readiness requires a real HTTP/CDP request from Marreta rather than running `--version`.

## Runtime findings

The stable Lightpanda release requires the exact PHP client Origin `http://127.0.0.1` to be allowed, and PHP Wrench requires a trailing slash in the WebSocket URL. Marreta 3.0.5 also passes `CURLOPT_NOBODY` to bundled Guzzle, which rejects the option even for `head()`. The local image removes that redundant option with an exact-match guard and a native HTTP build regression. Upstream main still contained the same option when checked.
