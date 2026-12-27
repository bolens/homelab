# Acceptance evidence

Date: 2026-11-04. Source baseline: `8e7b3b4`, branch `codex/infisical-pilot`.

## Source checks

- Eight focused tests pass: exact one-secret read, malformed value refusal,
  private/no-overwrite files, credential file and HTTPS requirements, redirect
  refusal, idempotent preparation, actual Compose raw-file rendering and required
  configuration rejection, SMTP trust/hostname rendering, and PostgreSQL secret
  isolation. Compose serialization doubles dollar signs when
  producing reusable configuration; the fixture accounts for that representation.
- `make validate` passes after installing the locked Node dependencies. The final
  run includes Markdown lint. Six existing tests skip across two native suites,
  and one externally generated Compose bundle is skipped. Later focused checks
  cover the added SMTP override and its eighth test.
- Preparation audit passes with the existing Stoat optional-example warning.
- Metadata audit passes with existing Asking/Harbor missing-Compose warnings.
- Repository hygiene passes. Generated catalog, topology and Pages are current.
- Focused shellcheck and `git diff --check` pass.

## Live observations

Infisical is running with its original digest, PostgreSQL 18 and Redis. The
application API and assets respond. One user, organization and project exist;
there are no machine identities. The LAN HTTPS route renders the login page.
The current configured public origin does not match Caddy's active Infisical
route. ConvertX is healthy on Grove; the original host has only its relay and
retired container.

The operator's recovery request reaches Infisical but email submission fails with
`ESOCKET: self-signed certificate`. SMTP points to the shared relay on port 25,
whose configured target is external. Mailpit contains no recovery message.
The relay also presents a certificate whose identity does not match `smtp-relay`.
Trusting that certificate alone therefore does not establish a valid connection
using the current hostname. Retain TLS verification and correct both trust and
hostname matching when fixing this connection.

## Remaining acceptance

No running service, live configuration, image or persistent data has been changed.
The captured relay certificate validates with explicit trust and its own DNS
identity. An optional SMTP override implements those settings without disabling
TLS verification. Privileged follow-up is waiting on Polkit authentication. Recovery
requires a verified backup before changes and a user-operated password recovery.
After legitimate sign-in, create the dedicated read-only pilot identity, preserve
the existing ConvertX signing secret, and perform the documented Grove backup,
render comparison, deployment, application/data checks and offline restart proof.
Repository tests are not live pilot acceptance. Private inspection evidence stays
outside Git; no disposable backup/restore copies have been created yet.
