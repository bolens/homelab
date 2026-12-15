# Acceptance evidence

Verified on 2026-11-20. Shlink runs on the same image and now mounts a local named
volume at its SQLite data directory. The original `/data` mount remains. The
live override requires the existing production volume and a private Infisical
cache.

The quiesced application snapshot restored with verified file bytes, metadata
and SQLite integrity. Shlink started on the restored copy in an isolated
network namespace. The Infisical pre-import recovery point also restored on an
isolated PostgreSQL server. The private receipts contain the actual snapshot
IDs and source paths.

Both Shlink recreations retained all original database rows. The baseline
contained 1,595 visits, 1,595 visit-location rows and one registered API key.
There were zero short links and tags. The configured API key authenticated
before and after both cutovers. HTTPS health and the effective runtime
comparison passed.

Both production values read back exactly from Infisical. Offline rendering
used the accepted cache and refused to proceed while the cache was absent.
The two retired env assignments and temporary imports, restores and staging
were removed. The accepted cache and encrypted recovery points remain.

The focused Compose checks and `make validate` passed. Repository validation
skipped the externally generated PostHog bundle.
