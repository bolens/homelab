# Acceptance evidence

Verified on 2026-11-06. Dedicated Infisical projects contain seven unchanged
production credentials each. Exact import read-back and effective Compose models
matched the original values before literal assignments were removed from ordinary
env inputs. The deployed containers preserve those values, including signing,
encryption and database credentials. Guarded private wrappers verify local caches
offline and preserve the complete owning override set.

RomM now runs the digest-pinned 5.4.1 image with MariaDB 13.0.2. Cal.com remains on
the published 6.2.0 image, whose contents were already current. Its dependency
images now run PostgreSQL 18.6-alpine and Redis 8.10.3-alpine. Native database
version commands confirmed these versions.

The actual app-data Restic snapshot and covered paths were verified by restoring
content and metadata. Consistent PostgreSQL dumps restored natively, including
the secrets manager before canonical writes. Native old-image application recovery
and new-image readiness passed on isolated internal networks without production
mounts, media or notification tests. MariaDB's native upgrade and check tools
passed before RomM's application migrations.

All 40 original RomM records are accounted for. Upstream migrations rename the
seeded permission groups and add eight grants. Existing user and credential bytes
are preserved. New startup notifications are additive records with valid user
references. All 122 Cal.com tables and 834 original rows retain their protected
values. Its startup reseeds the App catalog's updatedAt timestamps, so that field
alone is excluded from catalog fingerprints after an independent field comparison.

Live verification passed for native application HTTP, database checks, complete
configured credentials, unchanged mounts, volume identities, networks, resource
limits and settings. The empty ROM library was inventoried and checked in place.
Both actual TLS ingress endpoints returned HTTP 200. User login was not exercised.
The initial migration preserved RomM's pre-existing placeholder base URL and
checked its real Caddy hostname separately. The operator subsequently requested
the correction. A new verified Restic recovery point and native database restore
preceded an app-only recreation through the guarded wrapper. The base URL was
the only runtime environment change. Existing records, credentials, image,
mounts, networks and resource settings are preserved. The original database
container remained running, native readiness passed and HTTPS returned 200.

Eight focused helper tests passed across the two stacks. Real Compose container
creation preserved literal dollar signs, quotes, backslashes and Unicode in a
synthetic credential. Offline fingerprint tampering and ordinary-env shadowing
were refused. Public opt-in overrides rendered in isolated fixtures. Metadata,
Markdown, YAML and whitespace checks passed. make validate passed with 233 rendered
stacks and one generated upstream bundle skipped. Existing optional-example
warnings for Stoat and Unbound remain outside this change.

Operation-owned raw credential exports, synthetic fixtures, database staging and
disposable restores were removed. Compact private receipts, offline lifecycle
wrappers and the verified Restic snapshot remain. Normal Restic retention is
unchanged. No commit, push or shared feature-selector change was made.
