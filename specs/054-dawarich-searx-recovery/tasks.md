# Tasks

- [x] Inspect the running images, source pins and need for isolated recovery.
- [x] Verify Infisical recovery before canonical changes.
- [x] Verify Dawarich's backup and credential cutover.
- [x] Rebuild and verify the SearXNG and sidecar images.
- [x] Verify SearXNG backup, isolated rehearsal, cutover and cleanup.
- [x] Check the accepted caches and record validation evidence.

## Acceptance evidence

- The isolated Infisical recovery point restored 785 PostgreSQL tables and a
  verified Redis checkpoint before the credential imports.
- Dawarich's isolated PostGIS restore matched 76 live table counts. After
  recreation, the existing password authenticated over TCP and the watched
  import inventory matched. Removed eight retired assignments.
- SearXNG moved from `2026.9.8+3fdc6d753` to `2026.11.21+c6ee3e9fd`.
  The rebuilt images matched 36 deployed custom Python files and 82 PHP
  files. The isolated and live probes passed for JSON configuration, 11 custom
  engines, the patched client, and sidecar authentication. The live Valkey
  container was preserved and its checkpoint passed an isolated restore.
  Removed four retired assignments. A live `mwmbl4` search returned 14
  results through the patched sidecar. Four other sampled providers
  returned errors or timed out.
- Both deployment models rendered and refused missing caches. A fresh
  Infisical export matched the accepted caches byte for byte. All six
  application and dependency containers passed their health checks.
- Both origins returned application-specific health responses. The configured
  Dawarich hostnames did not resolve from the client vantage. SearXNG
  redirected to its authentication gate. The tested routes had no matching
  blackbox targets.
- Preparation scripts for the six previously flagged stacks passed ShellCheck
  and isolated first-run and rerun checks. Frigate and Recyclarr seed
  the fixed configuration paths declared by Compose.
- `make validate` passed after the preparation changes, with 247 stacks
  rendered and one externally generated bundle skipped. The preparation audit
  reported zero failures and three pre-existing advisory warnings.
