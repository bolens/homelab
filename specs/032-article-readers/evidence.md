# Acceptance evidence: Article readers

**Date**: 2026-11-05

**Source baseline**: `5beb9fe17f57b99755d1a77b55e06744426729e5`, with pre-existing working-tree changes preserved. This feature was specified before implementation. No commit, push or registry publication is claimed.

## Repository checks

- Isolated preparation tests: 2 tests passed. They cover repeat-run preservation, no lifecycle actions, private secret-template permissions, exact raw env delivery and refusal when the required secrets file is missing.
- Metadata audit: 234 records, zero failures or warnings.
- Preparation audit: 234 directories, zero failures. Existing optional-example warning for Stoat remains.
- Compose rendering through `make validate`: 231 stack examples, zero failures. The externally generated PostHog bundle was skipped by the owning validator.
- `make validate` passed. Native Caddy validation, graceful reload and complete browser checks also passed after the final forwarding-header correction.
- The full custom-image suite ran 15 tests with one workspace census failure caused by pre-existing ignored vendor/local Dockerfiles. All 8 image-selection/publication tests passed in an isolated public-source-input fixture that included the maintained Dockerfiles and new image entry. No unrelated vendor files were changed.
- The Marreta Docker build reproduced the original Guzzle HEAD failure and verified the patched application method through a real local HTTP fixture. The patch fails on upstream target drift; build test files are absent from the final image.
- Catalog, topology and Pages output were regenerated from owning sources. Markdown, dependency configuration and whitespace checks passed.
- Public-file secret audit: 38 explicitly selected files, zero secrets and zero skipped files. Three privacy indicators were reviewed as template email addresses. Runtime files and manager credentials were excluded from that fixture and the image context.

## Runtime checks

- Both reader roots and an article-sized public test page loaded through the public hostnames in the operator's signed-in browser after Authentik authentication.
- Anonymous public HTTPS checks covered eight reader/admin/fetch paths. Origin checks covered ten paths, including spoofed identity headers. All required authentication or denied access.
- Authentik uses single-application forward auth for each reader, with an explicit owner binding. Native policy checks allowed that owner and denied anonymous and other existing users. Existing applications and embedded-outpost configuration were preserved.
- Ladder fetched a controlled URL through the existing shared FlareSolverr. The solver logged the correlated request, and the temporary test rule was restored afterward. The shared solver was not recreated or upgraded.
- Marreta's `/up`, real application browser strategy, article pipeline and bootstrap administrator password check passed. The exact PHP WebSocket Origin and trailing endpoint slash were verified with the pinned Lightpanda image.
- Marreta secrets were stored in its dedicated Infisical project under the production environment and read back exactly before staging the mode-0600 raw file. Existing projects were preserved. Secret values are absent from image metadata/history, diagnostics shared with the user and public source files.
- New services publish no host ports. Shared infrastructure retained its images, mounts and environment. Caddy's main source file stayed unchanged while the two protected snippets were added and validated.
- Two proxied DNS records and two tunnel routes were added. All previous tunnel routes were preserved.

## Preservation and recovery evidence

- Authentik and Infisical used consistent PostgreSQL snapshot dumps restored into network-isolated matching-image fixtures. All table counts matched: 230 Authentik tables and 785 Infisical tables.
- Recovery configuration copies were restored and compared byte-for-byte. This was a routing/database change, not a complete Caddy certificate-store disaster-recovery drill.
- Marreta was quiesced for its complete persistent-storage copy. Isolated extraction, file completeness and SQLite integrity passed before recreation. Account and rule rows remained identical. Controlled test-request counters advanced within the recorded bounds; SQLite sequences remained valid. Existing persistent files remained present.
- Temporary restore containers were removed. Operation-created backup/restore copies were removed after the successful acceptance receipts. Existing backups and normal retention remain untouched.

## Limits

Publisher-specific paywall coverage was not established by the controlled public-page tests. Domain filters are not a network-isolation boundary, so access is restricted to trusted operators. Marreta retains its separate local administrator login after proxy SSO. The patched image is built locally until repository delivery publishes an artifact.

## Operational follow-up: edge Access and publisher failure

The operator explicitly requested Cloudflare Access for both existing reader hostnames. Two whole-host self-hosted applications were created through the authenticated dashboard because the available API credentials were read-only for Access changes. Each uses the existing owner allow policy and a 24-hour application session. Authentik, Caddy and tunnel routes were preserved. Read-back confirmed both applications and preservation of every pre-existing application definition. Eight anonymous root/admin/API/callback probes redirected to the Cloudflare Access login before reaching the origin.

A supplied NYT/Athletic URL was also evaluated. Ladder displayed the publisher's robot-block response. Native diagnostics in Marreta showed a NYT-specific Wayback fetch strategy, an application `HTTP_ERROR` response with status 502, and direct publisher HTTP 403 responses. A separate brief Authentik DNS failure appeared in Caddy logs around an Authentik recreation; current readiness and name resolution passed. No reader, solver or identity service was restarted during this diagnosis. The requested article remains unavailable through the current reader setup. This does not extend the controlled-page tests into a claim of NYT compatibility.
