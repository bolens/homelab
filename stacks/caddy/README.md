# Caddy

Reverse proxy with automatic HTTPS. Proxies to services on the host via `host.docker.internal`. Supports local DNS (e.g. AdGuard Home) and public access (Cloudflare Tunnel or port forwarding).

**Website:** https://caddyserver.com
**Docs:** https://caddyserver.com/docs/
**GitHub:** https://github.com/caddyserver/caddy
**Docker image:** `ghcr.io/bolens/homelab-caddy:latest`, or build the maintained [Dockerfile](Dockerfile).
**Releases:** https://github.com/caddyserver/caddy/releases

**Sensitive config:** The real `Caddyfile` is gitignored and never committed (domains, email, etc.). Only `Caddyfile.example` lives in the repo.

## Quick start

1. Copy `Caddyfile.example` → `Caddyfile` (gitignored). Edit domain(s) and `email` for Let's Encrypt.
2. For Cloudflare DNS-01 challenge (e.g. with Tunnel or wildcards): copy `stack.env.example` → `stack.env` and set `CLOUDFLARE_API_TOKEN` (see [Cloudflare API Tokens](https://dash.cloudflare.com/profile/api-tokens); needs Zone:Read + DNS:Edit).
3. Deploy (see below for Arcane vs host).

Plain-HTTP `reverse_proxy` targets in **`Caddyfile.example`** include `transport http { versions 1.1 }` so cleartext backends work with **Caddy 2.11+** and **Cloudflare Tunnel → `http://caddy:80`**. After you add new one-line proxies, run **`scripts/patch-caddy-h1-transport.py`** from the repo root (it updates this example, per-stack `caddy_snippet*`, and **`stacks/stoat/caddy/Caddyfile`**).

For optional Cloudflare Tunnel administration through the API, the token also
needs **Account: Cloudflare Tunnel: Edit**, scoped to the intended account. This
permission allows tunnel configuration changes throughout that account. Manage
existing permissions under [User API Tokens](https://dash.cloudflare.com/profile/api-tokens).
The private token value stays in `stack.env` as `CLOUDFLARE_API_TOKEN`; editing its
permissions does not require replacing the value or restarting Caddy.

## Split horizon: `home.arpa` / `.local` vs `*.example.com`

Tracked **`caddy_snippet.conf`** files almost always define **LAN** sites (`app.home`, `app.local` with `tls internal`) so Caddy can route by hostname on your network.

Prefer migrating the private DNS name to `app.home.arpa` and configure a single
`*.home.arpa` rewrite to the Caddy host in the LAN resolver. Keep `app.local`
where mDNS compatibility is useful. The reconciler documented in
[SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) automatically
advertises `.local` site labels for running Compose stacks.

Aliases defined directly in the main Caddyfile, such as the example
`router.local` reverse proxy, are not discovered from stack snippets. Add them
to `scripts/local-hosts.overrides` (for example, `+router`) before running the
reconciler.

**Public** routes are a **second** layer, only where a stack is meant to be reachable from the Internet (Cloudflare Tunnel to `http://caddy:80`, and/or origin TLS on `app.example.com` with `tls { dns cloudflare {env.CLOUDFLARE_API_TOKEN} }`). Those blocks must repeat the same upstream, **`transport http { versions 1.1 }`**, and (for tunnel) **`header_up`** for `Host`, `X-Forwarded-Proto https`, and `X-Forwarded-Host`, see [CLOUDFLARE.md](./CLOUDFLARE.md).

**Reality check:** that public layer was **never applied to every stack** in one pass. Only stacks whose snippets actually mention **`example.com`** get tunnel + public TLS in the repo; the rest are **internal-only until someone adds** matching `http://…` / `….example.com` blocks (and Cloudflare Tunnel public hostnames) for the hostnames they want. Stacks that should **never** be on a public hostname (e.g. some DB UIs, LAN-only infra, high-risk surfaces) should **omit** `*.example.com` on purpose and note that in a one-line comment at the top of the snippet.

## Configuration

The example returns `200 Caddy ready` for HTTP requests addressed to `localhost`
or `127.0.0.1`, preserving the container health check. Unconfigured HTTP hostnames
return 404. Keep that fallback after hostname routes when applying a JSON runtime
configuration. An empty default 200 response can otherwise hide a missing route
from an uptime monitor. Check application content as well as status codes.

The router UI example retries transient upstream transport failures at most twice
within three seconds, restricted to `GET` and `HEAD` after a failed round trip.
This handles intermittent embedded-server `EOF` responses without replaying
`POST` settings submissions. Keep these retries scoped to the router upstream
and preserve its authentication and access restrictions. See Caddy's
[retry settings](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#load-balancing).

Some router firmware sends malformed headers when downloading `syslog.txt`, such
as a separate `filename=syslog.txt` header line without a colon. The optional
`router-log-download.caddy` snippet handles that exact path with a browser download
page. It reads the same authenticated log-data endpoint as General Log and saves
the current log text as `syslog.txt`, not older rotated logs. It requires
JavaScript. Log text is never interpreted as HTML or executable code.
The router's read-only Save form POST is handled locally without forwarding its
form fields upstream. Login pages and failed reads
produce an error instead of a misleading log file. Log data stays in the browser.

The example imports the snippet once at top level and invokes
`import router_log_download` inside the router site. Existing installations must
add those imports to their private Caddyfile and gracefully reload Caddy after
validation. Keep the snippet and `router-log-download/` directory at their tracked
locations; `sync-snippets.sh` copies both into the folder that Caddy mounts. Apply it only to router sites;
retain existing router login, proxy authentication, and tunnel access controls.
No extra service, image, host port, or credential is needed. Caddy's HTTP parser
remains strict. Without JavaScript, copy the text from General Log.

Run the isolated Chromium checks with
`node --test tests/caddy/router-log-download.test.mjs` after installing the locked
Node dependencies and Playwright Chromium. They cover log fidelity, expired
authentication, failed reads with retry, and the download size limit.

| Item | Details |
|------|---------|
| **Ports** | 80, 443 (HTTP/HTTPS) |
| **Volumes** | `./Caddyfile` (ro), `./.snippets` (ro, copies of the site snippets), `caddy_data` (certs/data) |
| **Env** | Optional: `CLOUDFLARE_API_TOKEN` for DNS-01 (see `stack.env.example`) |
| **Network** | `ingress-admin` for observability/tunnel compatibility; `ingress-admin` for isolated Caddy-to-service traffic |

New web services should join `ingress-admin` when their only shared-network
dependency is Caddy. This limits lateral reach into the broad `ingress-admin` network
without changing public routes. Services that genuinely exchange monitoring or
tunnel traffic may retain `ingress-admin`.

- **Local DNS:** Add A records (e.g. `arcane.home`, `kuma.home`) to your resolver so hostnames point at this host. Use `https://arcane.home` etc.
- **Public (your domain):** Use Cloudflare Tunnel (see `stacks/cloudflare-tunnel`) or port forwarding + Let's Encrypt. Set hostnames and email in `Caddyfile`.
- **URL shortener (YOURLS):** The shortener is reverse-proxied at the same hostnames (e.g. urls.yourdomain.com, short.yourdomain.com). Set `YOURLS_SITE` in the stack to match. Login is handled by YOURLS itself (see `stacks/yourls`).
- **Optional HTTP forward proxy:** For CLI tools (e.g. Blackbird) that need to route traffic through Caddy, see the commented block in `Caddyfile.example`. Requires Caddy built with `github.com/caddyserver/forwardproxy`; the maintained image includes it, but the listener remains opt-in. When enabled, add `3128:3128` to the Caddy stack's `ports`.

### Site snippets

Caddy reads the site snippets from `stacks/caddy/.snippets`, mounted at
`/etc/caddy/import/stacks`, so existing `import` paths still work. Never mount the
whole `stacks/` folder: it holds every stack's secrets.

`sync-snippets.sh` fills that folder with each `stacks/<name>/caddy_snippet.conf`
and the router log download files. It needs `rsync`. `prepare-stack.sh` runs it
once. Run it again after you change a snippet and before you reload Caddy, or run
it from a timer. `sync-snippets.sh --check` changes nothing and fails when the
copies are old.

When upgrading from the old `../../stacks` mount, run the script before you
recreate Caddy. Otherwise Caddy starts with an empty folder and serves no sites.

The sync deletes copies that no longer have a source. These settings name what
it must keep and where it looks:

| Variable | Use |
|------|---------|
| `CADDY_DIRECT_SITES` | Sites whose snippet you write straight into `.snippets/<name>/`, because the stack is not in `stacks/` (for example, a private Arcane project). Example: `"chat search"`. If `stacks/<name>/caddy_snippet.conf` exists, that file is used instead. |
| `CADDY_EXTRA_FOLDERS` | Folders with sockets or sites that a private Compose file mounts over `.snippets/caddy/`. Example: `".panels .site"`. |
| `CADDY_STACKS_DIR` | The stacks folder, when the script runs from somewhere else. |

### Fixed ingress-admin address

Docker gives Caddy whichever `ingress-admin` address is free when the container
starts, so the address can change after a restart. Services that authorize
Caddy by source address break when that happens. The Woodpecker
[publisher broker](../woodpecker-ci/publisher-broker/README.md) is one: its
`trusted_proxy_cidrs` must name Caddy's exact address, and a stale entry makes
every credential redemption fail.

To pin the address:

1. Choose an unused address near the top of the `ingress-admin` subnet. Docker
   allocates the lowest free address, so high addresses stay clear of dynamic
   allocation. List the addresses in use with
   `docker network inspect ingress-admin --format '{{range .Containers}}{{.Name}} {{.IPv4Address}}{{"\n"}}{{end}}'`.
2. Copy `docker-compose.override.yml.example` to `docker-compose.override.yml`
   (gitignored) and set that address. A deployment that passes explicit `-f`
   files or private override paths must include this setting there instead.
3. Recreate Caddy, then confirm the running address with
   `docker inspect caddy --format '{{(index .NetworkSettings.Networks "ingress-admin").IPAddress}}'`.
4. Set each dependent service's trusted address to the same `/32`, for example
   the broker's `trusted_proxy_cidrs`, and recreate that service.

Never move another running container to free an address.

## Building Caddy with plugins

The maintained Dockerfile compiles Caddy 2.11.9 with Go 1.26.10 and includes Cloudflare DNS, layer 4, forward proxy and rate-limit modules at explicit source commits. Build it with `docker compose build caddy`. To use a separate registry or local image, set `CADDY_IMAGE` to that reviewed image before deployment. Building does not deploy the service.

Before updating, preserve private configuration, imported snippets, the existing DNS token, and `caddy_data`, including certificates and private keys. Verify an isolated restore and validate the complete configuration with the candidate image. After recreation, verify HTTP/TLS routes, required modules, and certificate preservation. Restore the prior compatible image and verified data if acceptance fails. Keep public ingress and authentication policies unchanged.

For deployments that require a stable proxy identity, set `ipv4_address` on
every attached network in the existing private runtime override. Check
`edge-services`, `ingress-admin`, `ingress-public`, `ingress-sensitive`, and
`security-research` individually; the admin address covers only that interface.
Verify that each address is available before pinning it, and preserve aliases,
routes and access controls. Compare the resolved Compose model and actual
container addresses after recreation. A recycled dynamic address may already
belong to another service's host egress policy.

Pin a reviewed image by immutable manifest digest through `CADDY_IMAGE` or the
owning private override. Ordinary reviewed Caddy recipes can be delivered through
GHCR. Publication does not deploy the proxy. Verify required modules, complete
imports (including generated routes in `/data`) and representative upstream
requests when adopting the image.

When Infisical supplies `CLOUDFLARE_API_TOKEN`, stage its existing value in a private local cache before deployment. Verify exact read-back and the complete Compose model before removing old env assignments. Caddy startup must read the cache locally so the proxy can start before Infisical and provide its ingress when the service is ready. Keep recovery credentials independent of this proxy and the secrets service.

## Deploy (keeping Caddyfile out of the repo)

- **From the host (recommended if you use this repo):** Clone the repo on the server, then in `stacks/caddy` create `Caddyfile` from the example and run `docker compose up -d`. Your real `Caddyfile` stays only on the host.
- **Arcane:** Don't deploy this stack from Git, the repo has no `Caddyfile` (it's gitignored). Instead:
  1. Put your real `Caddyfile` on the host somewhere only the server can see (e.g. `/opt/caddy/Caddyfile`).
  2. Create an Arcane project and paste the compose from the repo.
  3. Change the Caddyfile volume to that path, e.g.
     `./Caddyfile:/etc/caddy/Caddyfile:ro` → `/opt/caddy/Caddyfile:/etc/caddy/Caddyfile:ro`
  4. Change the `./.snippets` volume to the absolute path of `stacks/caddy/.snippets` on the host.
  5. Deploy. The public repo never sees your domains or email.

## Start

From this directory: `docker compose up -d`.
