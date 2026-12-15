---
name: oidc-integration-review
description: "Assess an owned application OIDC or OAuth login integration and its redirect, state, nonce and session boundaries."
---
# OIDC integration review

Identify the application, issuer, client type, expected callback URL and authorized test account. Use supplied discovery metadata and client configuration. Keep identity-provider administration and unrelated relying parties outside the task.

Inspect discovery issuer consistency, HTTPS endpoints, exact redirect allowlists and the scopes needed by the application. For authorization-code clients, review PKCE, state and nonce handling against the actual client type and flow. Avoid treating a public client identifier as a secret.

Capture an authorized login flow with tokens and authorization codes redacted. Check that a callback with missing or changed state is rejected before a session is established. Check return destinations using a benign operator-owned destination when authorized. Do not send a real code, token or cookie to an external endpoint.

Use supplied source or configuration to review issuer, audience, signature and expiry validation. A decoded JWT alone cannot establish signature verification. Distinguish frontend UI behavior from server-side session admission. Assess logout according to the provider and application contract.

Report each confirmed boundary failure with the relevant request sequence, actual session result and affected component. Preserve a valid recovery login. Suggest a minimal configuration correction and retest both rejection and successful normal login.
