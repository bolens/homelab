---
name: immich-oauth-state-review
description: "Assess GHSA-7j23-rprg-3g5q Immich OAuth state binding and forced account linking with disposable test identities."
---
# Immich OAuth state and account linking review

Assess GHSA-7j23-rprg-3g5q, published November 10, 2026. Read the current advisory and record the actual Immich image and version. The reviewed record lists affected versions through 3.3.6 and a fix in 3.4.0. This advisory describes a bypass of the earlier CVE-2025-43856 fix. Use the current advisory's identifier for this specific issue.

Establish whether OAuth and browser account linking are enabled. Use separate browser contexts and disposable Immich and identity-provider accounts owned by the operator. Preserve a recovery login. Trace state generation, cookie issuance, session binding and callback handling. State equality alone does not prove that the server bound the flow to the initiating user.

Compare an ordinary linking flow with a changed-state or cross-context negative control. Account linking changes persistent identity relationships, so use a test account or an isolated instance within the task's authorized scope. Keep authorization codes, cookies, PKCE material and tokens out of reports. Avoid linking an operator's production account to a test identity.

Report the prerequisites, state and session boundary, observed account relationship, patch evidence and cleanup. After remediation, verify rejection of the invalid flow and success of normal login and intentional linking.

[Vendor advisory](https://github.com/immich-app/immich/security/advisories/GHSA-7j23-rprg-3g5q)
