---
name: web-session-review
description: "Review login, logout, cookies and browser session boundaries on an authorized web application using supplied test accounts."
---
# Web session review

Use the application and test accounts supplied in the task. Establish expected login, logout, password-change and privilege-change behavior. Use separate browser contexts for separate users and a clean unauthenticated context.

Inspect session cookie Secure, HttpOnly, SameSite, Domain and Path attributes against the actual HTTPS origin and necessary cross-site login flow. Record header attributes with cookie values redacted. Check whether authentication responses or protected pages are cached in shared contexts.

Verify that protected endpoints refuse an unauthenticated context. With a disposable test session, verify whether logout invalidates the prior session and whether password or privilege changes invalidate sessions as the application's contract requires. Preserve another recovery session when the task permits account changes. Request missing mutation authorization before changing an account.

For CSRF assessment, inspect a state-changing endpoint, its token or Origin validation and the browser's actual cookie behavior. Prefer an operator-approved reversible action in a disposable test record. Explain the browser prerequisites and demonstrate the action's result before reporting CSRF. Missing headers alone do not prove exploitation.

Separate confirmed failures from hardening suggestions. Include the tested account role, exact endpoint, minimal reproduction, expected boundary, observed protected response and cleanup result. Redact passwords, cookies, tokens and personal records.
