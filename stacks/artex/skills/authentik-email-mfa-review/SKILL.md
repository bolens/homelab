---
name: authentik-email-mfa-review
description: "Assess CVE-2026-94606 Authentik email-authenticator enrollment and recipient binding in authentication flows."
---
# Authentik email MFA enrollment review

Assess CVE-2026-94606, tracked by GHSA-qgqp-xh8r-v73r and published September 9, 2026. Read the current vendor advisory and match the deployment's release branch. The reviewed fixes are 2026.2.7, 2026.5.7 and 2026.8.2.

Determine whether the authentication or enrollment flow enrolls an email authenticator, and whether the test account has already enrolled that factor. The reported bypass requires knowledge of the user's password and concerns enrollment recipient binding. Existing factor types and completed enrollment can have different applicability.

Review the configured flow and its established email identity. Use a disposable account and controlled mailbox for a normal enrollment and a recipient-binding negative control. Sending messages and changing enrolled factors are task effects that must be authorized. Preserve an independent recovery login and avoid changing a production administrator's factors.

Verify the server-side binding and final session result. A visible email field alone does not establish a bypass. Redact codes, passwords, cookies and mailbox contents, and remove only the disposable enrollment owned by the test. Report feature and account-state prerequisites, tested release, observed recipient/session behavior and patch evidence. Retest normal enrollment and rejection of a mismatched recipient after remediation.

[Vendor advisory](https://github.com/goauthentik/authentik/security/advisories/GHSA-qgqp-xh8r-v73r)
