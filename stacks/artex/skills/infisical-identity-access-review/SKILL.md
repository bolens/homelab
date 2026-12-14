---
name: infisical-identity-access-review
description: "Verify Infisical machine-identity least privilege across projects, environments and secret paths using synthetic canary secrets."
---
# Infisical identity access review

Establish each workload's intended project, environment, secret paths and operations. Inventory identity roles, policies, authentication methods and token lifetime from selected metadata. Authentication success and authorization scope require separate checks.

Construct an allowed-and-denied matrix including the intended canary path, a sibling path, another environment and another project. Use synthetic secrets in an operator-approved test location and the workload's actual machine identity. Test only the operations included in the task. A list denial does not establish that a direct named-secret read is denied, and a successful read does not imply write permission.

Keep credentials and returned values in memory or private temporary storage. Report key names, scope and pass/fail results. Avoid bulk exporting unrelated production secrets or replacing real workload values with test data. Preserve existing tokens while reviewing their scope.

Review the delivery consumer separately. Check which identity refreshes the accepted cache, who can read it, how failed refreshes preserve it and which runtime inputs take precedence. Verify offline rendering from the accepted cache without interrupting Infisical. Credential rotation requires coordinated server and client changes.

Report the effective identity, tested resource and operation, expected policy and observed authorization result. Remove only the synthetic fixtures owned by the assessment. Retest intended access and rejected neighboring scopes after a policy change.

[Infisical identity and access](https://infisical.com/docs/documentation/platform/identities/overview)
