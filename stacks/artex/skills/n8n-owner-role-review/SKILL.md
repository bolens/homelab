---
name: n8n-owner-role-review
description: "Assess n8n owner-account protection for GHSA-q8rc-7m84-mfvj when custom instance roles include user-management permissions."
---
# n8n owner-account protection review

Assess the November 13, 2026 advisory GHSA-q8rc-7m84-mfvj for the owned n8n instance and test identities supplied in the task. The advisory had no assigned CVE at authoring time. Check the current vendor record for an identifier and updated branch information before reporting.

Record the running n8n version, image and edition. The vendor lists fixes in 2.47.6, 2.48.3 and 3.2.2. Match the deployment's release branch against the current advisory and any supported vendor backport. Do not treat these parallel branch fixes as one simple numerical range.

Determine whether custom instance roles are enabled and whether an untrusted or disposable test user holds user-management permissions through such a role. Built-in roles and absent licensed features can have different exposure. Review supplied role configuration or an authorized administrator's read-only inventory first. Record the minimal feature and permission evidence.

The reported boundary concerns other users obtaining an owner password-reset link or changing the owner's role. Inspect the server-side authorization path from supplied source when available. For behavioral validation, use a disposable isolated n8n instance with an owner account and custom-role test account, and compare both roles against the same operation.

Preserve the live owner account. Account changes, password-reset delivery and owner-role changes require explicit task authorization for those effects. Use a controlled test mailbox when a reset flow is part of an approved reproduction. Redact reset links, tokens, email addresses and credentials. Never treat an administrative UI restriction as proof of server-side enforcement.

Report version applicability, edition and feature availability, custom-role permissions, actual authorization behavior and tested identity. A low-privilege request returning protected owner data or admitting the protected operation supports a finding. An affected version alone establishes a candidate requiring the documented prerequisites. Retest owner protection and permitted ordinary user-management actions after remediation.

[n8n vendor advisory](https://github.com/n8n-io/n8n/security/advisories/GHSA-q8rc-7m84-mfvj)
