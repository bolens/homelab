# Deemix deployment validation

Validated 2026-11-13 against the dirty working checkout. Existing unrelated changes and branch ownership were preserved. No commit, push, merge or release was requested.

## Repository evidence

- Complete Compose, environment example, metadata, preparation, ingress example and README added under `stacks/deemix`.
- Immutable upstream v4.7.0 image, no host publication, dedicated configuration volume, existing-only media bind and disabled recursive media ownership repair.
- Preparation fixture verified repeated execution, preserved operator environment/snippet, missing-storage refusal and absence of lifecycle commands.
- Four native secret-staging tests passed: required keys and shape, mode 0600, no-overwrite/symlink refusal, private parent directory and failed-fetch preservation.
- Metadata, preparation and hygiene audits passed. Catalog, topology and Pages were regenerated from source.
- `make validate` passed. The externally generated PostHog bundle was skipped. Existing optional-example warnings remain for Stoat and Unbound.
- Focused Markdown lint and whitespace checks passed.

## Runtime evidence

- Container is healthy with no published host ports. A bounded write test reached the configured download bind and was removed.
- Configuration files survived recreation after initial startup normalization. Runtime logs were excluded from configuration preservation comparisons.
- Basic authentication was replaced with the existing reusable Homelab owners Cloudflare Access policy. No bypass or additional allow policy was added.
- Cloudflared validates the exact Access audience. Caddy HTTP ingress accepts only the connector address; direct HTTP, forged identity headers and direct TLS receive 403.
- Anonymous public requests redirect to Access. Owner SSO completed in the user-selected browser tab and returned to Settings.
- Owner-provided DEEMIX_ARL was fetched from Infisical and installed as native `/config/login.json`, mode 0600 and configured application ownership. Exact read-back and healthy restart passed. The browser showed the expected owner account logged in.
- Upstream reads native login.json rather than a DEEMIX_ARL environment variable. The committed staging helper renders that native format and never deploys or logs the value.
- Owner-authenticated WebSocket upgrade returned 101 through Cloudflare Access. A browser warning was traced to a Quad9 negative DNS cache entry for the newly created hostname. A temporary exact-host DNS route to the existing Cloudflare resolver removed the warning and produced the successful upgrade. Temporary diagnostics and the DNS route were removed after verification. Upstream negative DNS caches may persist until their TTL expires.

## Recovery and remaining checks

Verified existing Restic recovery points cover Caddy configuration/data and a consistent Infisical dump. The final app-data snapshot additionally covers Deemix configuration and native login credentials. Caddy and login bytes were restored exactly, and the database dump restored successfully into an isolated PostgreSQL instance. Compact snapshot IDs and private receipts remain outside Git. Staging databases and restore containers were removed; no snapshot retention was changed.

An account-specific music download was not performed. Media was not copied into Restic or an ad hoc backup. Private ingress rollout, other DNS zones and unrelated services were not changed.

## Follow-up: user browser reconnect

The owner reproduced the live-connection warning after the initial temporary DNS route was removed. The configured recursive resolver still held the pre-creation negative answer. Kept the exact-host route only until the upstream TTL expired. At 16:41 UTC, Quad9 returned positive A/AAAA answers. Removed the temporary route, restored the original interface DNS state, cleared local caches and confirmed system resolution. Reloaded the affected Home tab successfully with normal DNS and no live-connection warning. The account remained logged in. The requested FLAC setting was unavailable because the current account is Free; bitrate settings were left unchanged.
