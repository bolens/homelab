# Acceptance

The Mealie and Linkding owner migrations are operationally accepted. Both real
OIDC callbacks returned to the original accounts and survived reload. Native
checks preserved account IDs, password hashes, signing values, original records
and protected files. Project-only Infisical readers passed read, write-denial
and cross-project denial checks; cached recreation passed without fetching
secrets at startup.

Mealie 3.30.0 passed an isolated upgrade from a verified complete restore,
including the selected image's migration sources and original-record
projections. Its native email test succeeded and the operator confirmed inbox
delivery with the canonical public link. Linkding 1.47.0 has no native SMTP
workflow to verify.

The added household Google source passed native isolated admission tests,
including rejected unverified, unlisted and cross-account identities. A fresh
Google → Authentik → Mealie owner login and reload succeeded. The additional
member is a separate non-admin OIDC user in the existing household. The
Authentik member remains inactive until a real verified Google login, and is
denied access to other applications. The operator deferred that member's own
consent/login test; do not treat it as completed acceptance.

Google rejected the owner's alternate sign-in addresses as separate OAuth test
users, despite their association with the already-listed primary Google account.
No separate Google accounts were created to bypass that restriction.

The four secret-staging boundary tests, both optional Compose fixtures and
`make validate` passed. Repository validation retained its existing optional
generated-bundle and application-test skips; this is not a strict `ci-local`
claim. Generated Pages content was rebuilt. Private operation receipts, source
captures and screenshots remain outside Git.

Completed operation-only backup, restore and diagnostic copies were cleaned.
The latest household rollback archives and configuration remain pending the
member's deferred real login. Existing backups and retention policies were
preserved. No repository commit, push or merge is claimed.
