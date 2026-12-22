# Feature Specification: Mealie and Linkding SSO and secrets

**Feature Branch**: `codex/infisical-pilot`
**Created**: 2026-11-06
**Status**: In progress
**Input**: Continue Authentik SSO and Infisical secrets rollout, with native email verification where supported.

## User Scenarios & Testing

### Existing-owner sign-in (P1)

The existing Mealie and Linkding owner signs in with Authentik, retains the same account, permissions and data, and stays signed in across reload. Local password login remains available. Linkding's reported saved-login failure is investigated before enabling SSO.

Acceptance: exact callbacks, owner-only authorization, RS256 and PKCE, standard profile/email scopes, successful real callbacks, no duplicate accounts and unchanged protected records.

### Cached secret delivery (P1)

Mealie preserves both existing signing files and receives its new OIDC credential from a dedicated Infisical project. Linkding keeps its existing Infisical password and adds its OIDC credential to the same project. Each consumer uses a project-only reader, with one-hour access tokens and 30-day client credentials.

Acceptance: byte-equal existing signing values, read/write and cross-project authorization checks, private cache, no bootstrap credentials inside apps, and recreation from cache without contacting Infisical.

### Native email delivery (P2)

Mealie sends its native test email with links using its canonical public origin. SMTP acceptance and actual inbox receipt are recorded separately. Linkding's installed application is checked for native mail workflows before any mail capability is claimed.

## Functional Requirements

- Back up all affected persistent state and configuration, then verify isolated restores before migration.
- Preserve account IDs, password hashes, roles, reference data, bookmarks and user files.
- Initially restrict SSO to the existing owner. Expand Mealie only to explicitly approved, separate household identities as described below. Keep registration disabled and certificate validation enabled.
- Preserve Mealie signing files. Environment SECRET values do not override the installed file-derived settings.
- Leave ingress exposure and existing integration credentials unchanged.
- Keep private operational state and secrets outside Git. Preparation neither fetches secrets nor starts apps.
- Retain verified rollback state until live account, data and mail acceptance completes.

## Success Criteria

Both original owners complete fresh SSO and reload with no duplicates or data loss. Existing local login remains usable. App startup uses only staged caches. Mealie's native mail reaches the owner with the correct public link. Unsupported mail features are explicitly documented.

## Added scope during rollout

The operator requested the latest stable Mealie release and Google sign-in for
household addresses from the existing Access policy. Upgrade Mealie to verified
3.30.0 with an isolated migration and original-record preservation proof. Google
uses Authentik because Mealie has one native OIDC provider. Keep owner aliases on
the existing account. Additional people receive separate non-administrator users
in the intended Mealie household, limited to the exact approved Google addresses.
Preserve existing owner-only identity sources and other applications' policies.
Verify Google email ownership before admission, test denied addresses, and retain
an explicit handoff for a household member's own consent/login when necessary.
