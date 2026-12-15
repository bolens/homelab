---
name: litellm-credential-boundary-review
description: "Assess recent LiteLLM proxy-admin escalation and credential disclosure advisories using edition, provider and authentication prerequisites."
---
# LiteLLM credential boundary review

Assess the owned proxy with its actual installed LiteLLM version, image, edition, authentication mode and configured provider types. Record patch evidence for the matching release branch. Read the three vendor advisories below at use time.

CVE-2026-114612 concerns internal-user escalation through reuse of the encryption salt for session credentials. Review the version ranges and experimental-login setting in its advisory. GHSA-w4c7-34wj-hqm8 concerns unauthenticated file disclosure on Enterprise-licensed proxies. Edition is an essential prerequisite. GHSA-2rwg-2wh4-7c4f concerns authenticated Azure Entra credential overrides. Check Azure model routes and API-key environment configuration using key names and presence indicators.

Map anonymous, service-key, internal-user and administrator access separately. Use supplied disposable identities. Verify expected authorization with ordinary requests first. Exercise sensitive file-read or credential-override paths in an isolated clone with synthetic credentials and controlled endpoints. Use a synthetic canary to demonstrate disclosure. Preserve real master keys and provider secrets outside reports and request captures. Reading a secret does not authorize using it for further access.

Report each advisory separately with feature prerequisites, patch evidence, tested identity, actual boundary result and remediation retest. Keep unavailable licensed features and unverified routes explicit.

[Salt-key escalation advisory](https://github.com/BerriAI/litellm/security/advisories/GHSA-7hp6-4w63-5g45)
[Enterprise file-disclosure advisory](https://github.com/BerriAI/litellm/security/advisories/GHSA-w4c7-34wj-hqm8)
[Azure Entra disclosure advisory](https://github.com/BerriAI/litellm/security/advisories/GHSA-2rwg-2wh4-7c4f)
