# Reader improvement evidence

Date: 2026-11-05. No commit, push or publication is claimed. Implementation and verification are complete.

## Changes and source checks

The existing shared checkout and unrelated changes were preserved. Complete Readeck and Wallabag contracts were added, alongside guarded Ladder and Marreta image patches. Readeck 0.23.5 uses native OIDC and an explicitly initialized UID 1000 volume with nocopy. Wallabag 2.6.14 uses SQLite and whole-site forward auth. Both publish no host port.

Marreta's build reproduces the original HEAD incompatibility and passes six preferred-strategy, fallback and error cases. Ladder builds checksum-verified v0.0.23 sources and tests rendered solver responses without target refetch, direct static assets and invalid/missing solver responses. Public preparation fixtures ran twice with Docker stubbed, preserved operator files, retained mode 0600 secret templates and rendered the original Compose contracts.

Metadata and preparation audits passed. Preparation retains the existing optional Stoat example warning. The full repository gate passed with 233 Compose examples rendered and the externally generated PostHog bundle skipped. Public source audits found no supported secret patterns. This is working-tree validation, not a CI/publication claim. The pre-existing custom-image census limitation involving ignored/vendor Dockerfiles remains outside this change.

## Secrets, identity and ingress

Consistent Authentik and Infisical database snapshots restored into isolated network-disabled matching PostgreSQL fixtures. All 230 and 785 public table counts matched respectively. New Readeck and Wallabag secrets were stored in scoped Infisical projects and compared exactly with private staged raw env files. Runtime equality was verified for both and the preserved Marreta secrets. Ladder requires no app secret under the chosen authentication arrangement.

Native policy-engine checks permit only the existing owner for both new Authentik applications. Readeck's OAuth client secret matches its staged value. Owner admin claims are explicit, and provisioning additional accounts is disabled. Wallabag was attached additively to the embedded outpost. Its default password was replaced through the native CLI and the old default was rejected in an actual login test.

Both new whole hostnames use the existing owner-only Cloudflare Access policy and 24-hour sessions. All 40 prior Access definitions were unchanged. DNS records are proxied and the existing tunnel's 144 prior routes were preserved. Caddy imports validated and reloaded successfully. Twelve anonymous root/admin/API/callback probes redirect to Cloudflare Access.

The browser completed Readeck's public native OIDC flow as the owner, retained admin navigation and displayed the saved article. Wallabag's public flow passed the outer gates and reached its local login. Local credentials and saved article retrieval were independently verified through native application requests.

## Application data and retrieval

Scoped quiesced backups were restored to isolated copies before existing reader updates. Marreta and shared FlareSolverr passed health and persistent-data comparisons after rollout. Original Ladder settings and rules survived. Readeck's initial volume population reset ownership to root, causing its config write failure. Ownership was repaired after preserving its state, and nocopy now protects initialization.

An initial preservation comparison also caught Readeck refreshing SQLite optimizer statistics. The verified state was restored successfully. The corrected comparison excludes sqlite_stat metadata and still checks application records, original files and database integrity. The corrected endpoint rollout preserved those records and files.

Both new libraries saved and retrieved controlled article content. Readeck's temporary test token was revoked. Wallabag's temporary OAuth client and associated credentials were removed. The saved setup articles remain as reviewable proof.

A private eight-case publisher matrix covers controlled public content, the supplied NYT article, a missing/unarchived URL and a login URL. Both existing readers retrieved the controlled content, with Marreta's actual processed HTML checked separately from its API's URL response. The NYT article remains blocked: Ladder displays the publisher block and Marreta returns CONTENT_ERROR. Missing/login cases are classified separately. Ladder's upstream handler can return HTTP 200 for upstream error bodies, so response status alone is insufficient extraction proof.

Actual shared-solver navigation succeeded. A temporary owned-domain Ladder rule exercised the patched rendered response path through the real shared solver. Original rule bytes were restored exactly afterward.

## Network isolation and monitoring

Static IPv4 and MAC endpoint bindings live in ignored per-stack overrides selected by private COMPOSE_FILE settings. Scoped native bridge and inet nftables rules deny private/special-use destinations, Docker bridge networks and host access. Only exact solver and CDP dependencies are allowed. NET_RAW is dropped. The dedicated systemd policy precedes Docker without restarting the Docker daemon. Recovery copies are retained under the ignored reader configuration directory and included in backup scope.

All six actual fetcher namespaces passed public HTTPS retrieval and private TCP denial tests, correlated with firewall drop counters. IPv6 deny rules are installed and syntax-checked. No live IPv6 listener test is claimed.

Kuma's stale Docker socket mount was detected and refreshed. Scoped container, internal reader and independent Authentik readiness monitors were added after verifying an isolated Kuma restore. Existing monitor configuration, notification associations and history were preserved. All ten new container, reader readiness and Authentik monitors report UP after the existing fleet startup queue drained. Actual CDP navigation also passed after isolation.

## Backups, feeds and limitations

Restic remains the sole scheduler, with existing daily source paths covering the reader settings, keys, overrides and named volumes. A retained scoped encrypted snapshot was restored with Restic verification, and all three reader SQLite databases passed integrity checks. Daily raw-volume coverage remains distinct from the quiesced recovery snapshot used for this proof. Backrest plans and hooks were not changed.

FreshRSS has one existing subscription, its own release feed, which already provides full content. Its 17 entries and SQLite integrity were verified, and no speculative selector was applied. Per-feed extraction guidance was added for future truncated subscriptions.

Official Readeck and Wallabagger extensions omit cookies on background API calls. Their native API requests are blocked by whole-site Cloudflare Access even after browser sign-in. No API authentication bypass was added. Browser applications work, while extension use needs a separately designed private authenticated route. No publisher subscription accounts or credentials were invented.

## Operational records

Private receipts retain image IDs, backup/restore comparisons, policy tests, secret equality, the publisher matrix and runtime checks. After successful verification, operation-created temporary dumps, restore copies, secret duplicates and helpers were removed. Normal retained Restic snapshots, runtime configurations and unrelated backups are preserved.
