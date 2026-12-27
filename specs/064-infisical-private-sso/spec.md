# Private Infisical SSO image

Prospective specification, 2026-11-04. Supersedes the pilot-only limitation solely
for the user-authorized SSO image and identity-provider work. Further secrets
rollout remains a separate acceptance stream.

## Requested outcome

Maintain a private Harbor image of the latest reviewed Infisical version with
self-hosted capabilities available, including organization OIDC, email-domain
verification and audit-log collection/retrieval, and configure Authentik plus Cloudflare, GitHub and Google where
provider capabilities and access permit. Preserve upstream notices. Source and image publication stay private; this specification does not assert
different upstream licensing rights.

## Acceptance

- Source and runtime are pinned to the same inspected upstream version. Changed
  upstream preimages refuse patch application. No live credentials enter builds.
- An explicit private-image setting enables a reviewed allowlist of self-hosted
  capabilities. Preserve license verification and billing/expiry metadata, plus
  configured access policies, membership, token validation and MFA enforcement.
  Do not automatically configure integrations or claim unavailable managed services.
- Email-domain verification must use the normal organization DNS proof. Verify
  audit-log collection and retrieval from a known authenticated action; making a
  settings panel visible is insufficient.
- Native Google/GitHub paths retain upstream protections and need no feature patch.
- Build context excludes runtime config. No image is published to public GHCR.
  Harbor target project is private and access uses an existing scoped credential
  or an operator-approved new scoped credential.
- Isolated tests verify opt-in/disabled behavior and unrelated feature preservation,
  application health, OIDC configuration/login, local login, recovery and existing
  machine-secret reads. Unknown or invalid identities must fail.
- Before live replacement, verify a consistent backup by isolated restoration;
  preserve images, keys, data, mounts, environment and canonical origin except
  reviewed SSO additions. Keep local owner login and SSO enforcement unchanged.
- Every touched email-capable live app requires an app-originated test and actual
  delivery confirmation. Existing accepted evidence can be reused when source,
  configuration and runtime relevant to that proof remain unchanged.
- Provider registration requires concrete redirect URI and trust scope review;
  account credentials and recovery steps stay user-controlled.

## Canonical ingress addition

The user additionally authorized repairing the existing public hostname through
Caddy and Cloudflare Tunnel, corrected the canonical hostname to the existing
secrets hostname, and requested forwarding the alternate Infisical hostname to
it. Keep real deployment hostnames only in private operational evidence. The
canonical route must return real application HTML/static assets and status JSON;
the alias must redirect with path/query preserved. Back up and verify current
Caddy, DNS and tunnel configuration before scoped edits. Preserve unrelated
routes and existing access policies; do not claim Cloudflare Access protection
when the account has no Access applications.

## Scope limits

No fake license token, billing changes, indiscriminate metadata manipulation, unrequested public ingress
expansion, automatic role elevation, database reset, or application version upgrade.
Configuration of an Access gateway alone does not establish Cloudflare federation.
Report unsupported provider roles explicitly. Keep previous image rollback available.
