---
name: security-fix-retest
description: "Retest a specific reported security issue after remediation and produce a concise evidence-based acceptance report."
---
# Security fix retest

Read the original finding, authorized target, reproduction and intended fix. Identify the smallest request sequence or configuration comparison that can distinguish a repaired boundary from an unavailable application. Preserve the original finding identifier and evidence references.

Repeat the original reproduction with the original permission level and a current disposable session or record. Keep target, protocol, route and relevant preconditions comparable. Explain changed preconditions explicitly. Never replay a destructive payload or uncertain state-changing request without authorization.

Verify both rejection of the original unauthorized action and success of the intended authorized workflow. Check the response content and resulting state, since a changed status code alone can hide continued access or an application failure. Where possible, compare server-side authorization or configuration evidence with the observed response.

Use one of fixed, still reproducible or inconclusive. An unreachable origin, missing account, blocked vantage or exhausted test budget is inconclusive. Keep unrelated observations separate from the retest conclusion.

Report timestamp, vantage, source finding, tested version or configuration, exact redacted steps, expected and observed behavior, evidence and any remaining gap. Remove disposable records and local captures owned by this retest when authorized. Retain the compact receipt needed to audit the result.
