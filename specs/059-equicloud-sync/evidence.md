# Acceptance evidence

Recorded 2026-11-24 against base revision `5beb9fe1` plus the existing working tree. This specification preceded the EquiCloud implementation. Unrelated existing changes were preserved; no commit or push was requested.

## Source and configuration

- Upstream Equicord/Equicloud revision `a974dde68414a75665972a1f6cc8b191374739de` matches the deployed API image revision label.
- API, database and Caddy use immutable image digests in the portable contract.
- A dedicated Infisical project owns all three prod:/ configuration values. Export/read-back matches the accepted owner-only local and deployed raw env caches exactly. Both requested account IDs are configured. Discord returned `invalid_grant` for a deliberately invalid code rather than rejecting the client credentials.
- Grove's automatic Docker subnet pools were exhausted. The explicit-IPAM override uses two small, non-overlapping subnets checked against existing Docker networks and IPv4 host routes. Existing networks were preserved.
- Scylla's startup reserve required headroom beyond its working-memory setting. The personal instance uses one shard, 1 GiB working memory and a 3 GiB container limit. No existing EquiCloud application data existed before installation.

## Repository verification

- Isolated preparation runs preserve operator environment and Caddy files and synchronize only the documented `.env` mirror.
- Secret staging preserves literal punctuation, writes mode 0600, rejects insecure endpoints, malformed/missing/unexpected values, existing outputs and symlinks.
- Exact base and optional-IPAM Compose fixtures render using public examples and synthetic raw credentials. Every tmpfs mount path is absolute.
- Metadata audit: 253 records, zero failures or warnings. Preparation audit: zero failures; four pre-existing optional-example warnings outside this stack.
- `make validate` passed after the runtime corrections. The renderer reported one externally generated bundle skipped. YAML, Markdown, shell, metadata, preparation, generated catalog/topology/Pages checks completed.
- Public-file secret/privacy scans are recorded with the final operational receipt. This is a working-tree addition, not a publication/history audit.

## Live verification

- A new Restic snapshot of the existing tunnel configuration and DNS baseline was restored in isolation; bytes and mode 0600 matched. The exact snapshot identifier is retained in the private deployment receipt.
- Added only the requested hostname route and proxied DNS record. All existing ingress rules compare equal to the captured baseline. Two existing app hostnames still return HTTP 200.
- All three containers report healthy. HTTPS `/health` returns database-backed `{"status":"ok"}`. `/v1/oauth/settings` advertises the intended application and HTTPS callback. Anonymous `/v2/manifest` returns 401; metrics returns 404.
- Discord origin CORS is allowed; an unapproved origin receives no CORS permission. Existing edge browser-integrity policy rejects the default Python user agent; ordinary browser-agent HTTPS probes pass. No edge protections were weakened.
- Docker publishes no host ports for any service. Scylla joins only the internal database network, shared solely with this API.
- Fresh users/auth/data table counts are zero. The accepted deployment launcher renders offline from its local credential cache.
- Temporary isolated restore, backup password staging and upstream review clone were removed. Accepted runtime inputs, Infisical canonical values, database volume and compact recovery receipts remain. Restic snapshot retention was unchanged.

## Manual acceptance remaining

Discord client authorization and a disposable setting synchronized across two Equicord clients remain a user-side check. Health, valid credentials and denied anonymous requests do not substitute for that client test. A full isolated Scylla service restore and recurring remote-app-data backup schedule were not established by this fresh-install operation; future updates must follow the documented app-data backup and restore gate.
