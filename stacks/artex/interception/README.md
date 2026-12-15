# Interception controls

`policy.json` owns nine custom rules, tool coverage and manual template restrictions for upstream commit `ac5e714eb69f869891ec2ca12fbcaebd265d1d7f`. Native rule and template records persist in PostgreSQL. Keep this directory with configuration backups.

`configure.reconcile(api, policy)` applies the policy through an authenticated native API adapter. The adapter accepts `(method, path, body=None)` and returns decoded JSON. Deliver its credential from Infisical and keep it out of logs. Run only after the stack's recovery checks. Reconciliation refuses existing tasks, unreviewed custom tool names, and built-in denials with changed actions or insufficient priorities. It enables all built-in denials, preserving their patterns and priorities, and preserves operator rules and template content. A second pass must report zero changes. It enables agent-driven `spawn_task` for its existing Auto-agent binding. The scope-administration rule still requires per-spawn human approval, expiring after five minutes with denial.

Built-in denials retain priorities 80–100. Sensitive material and account/deployment operations require approval at priorities 75 and 70. Tool/scope administration requires approval at 65. Parsed `pwd`, `whoami` and `uname` commands are allowed at 20. Network calls require approval at 15. Shell execution, interactive sessions, Monitor, file writes and deferred tools require approval at 10. Every custom approval expires after 300 seconds with denial. Compound commands, redirections and substitutions cannot use the identity-command allow rules. The LLM judge remains disabled.

Tool coverage includes `Read` for sensitive-path rules and `ExecuteExtraTool` for deferred MCP/custom execution. Both seeded MCP servers remain disabled. Review new direct custom tool names before activation, add an explicit approval rule and include the name in enabled tools. Tool coverage is an exact-name configuration, so new tools need review.

## Manual target selection

The eight assessment templates include link-local IPv4/IPv6 blocks and instructions requiring exact target selection, per-operation approval, canaries and secret redaction. They preserve each assessment's existing instructions. Native templates do **not** save the target-gate switch. Enable **Target Gate** when creating every task in the UI, or generate a native request:

```sh
python3 interception/task_request.py \
  --template /private/manual-template.json \
  --inventory /private/configured-origins.json \
  --target https://app.example.com > /private/task-request.json
```

The template file is one native template object. The inventory is a JSON array of configured HTTPS origins. The command emits JSON and never submits or starts a task. Review the request before manually submitting it to `POST /api/tasks`. Creating a task is an operational action and can trigger planning. The request enables `target_gate`, leaves `seed_first_intent` false, sets a 30-minute task timeout, avoids company-wide asset links and blocks every unselected configured hostname. Selected origins are listed in the goal. Paths, wildcards, credentials, link-local targets and hosts absent from inventory are rejected.

The native target gate asks for approval of declared hosts and ports with resolved addresses. Review each request against the selected origins. Do not approve a discovered target solely because the company owns it. Supported HTTP dialing and redirect handling also check the gate. Its default wait bound is five minutes. Target approval requests can remain pending after that wait, with execution blocked. The 300-second deny timeout above applies to the custom tool-approval rules.

## Enforcement limits

Planner and Main apply built-in denials and the optional target gate. They do not apply custom tool rules or the LLM judge. Custom rules protect full-guard paths such as workers and chat. Template instructions are prompt constraints. Task coverage scopes are inventory, not an authorization boundary. Asset rules block matching destinations but do not turn the selected list into a universal allowlist. A selected hostname at a different port still needs review.

Shell commands can construct destinations at runtime. The target gate cannot prevent every undeclared subprocess connection. These controls provide approvals and audit evidence within upstream's supported paths. Use a separately restricted runner/network policy when a task requires enforced egress isolation. Traffic rewrite rules are not an enforced protection in this upstream revision. No image, network, firewall, secret delivery or ingress changes accompany this policy.

## Verification and recovery

Run `python3 -m unittest discover -s interception -p 'test_*.py'`. For native matching, copy `native_policy_test.go.example` into a disposable checkout at the pinned commit as `intercept/homelab_policy_test.go`. Set `HOMELAB_POLICY` to the absolute `policy.json` path and `HOMELAB_BUILTINS` to a private native rules export containing the original built-in rules. Run `go test ./intercept ./guard`. Set `ARTEX_PG_DSN` only to a disposable database to exercise database-backed target approval and timeout cases. Never point upstream tests at the application database. Matching fixtures contain command text but do not execute those commands.

Before live changes, verify the scoped Restic snapshot, app files and an isolated PostgreSQL restore. Afterward verify native rule values, built-in preservation, all eight templates, tool settings, empty task inventory, health and a zero-change second reconciliation. Restore the verified database with its compatible image and configuration if preservation fails. Retain the recovery snapshot and compact receipts, then remove disposable databases, restores and database staging.

Native `spawn_task` inherits Target Gate and block rules from the calling task when its scope is gated. It does not expose those settings as parameters and does not copy pins or allow rules. The optional `homelab_spawn_scoped_task` custom tool verifies an explicit parent scope, narrows to one origin, sets a finite timeout and creates the child with read-only source-task inheritance. Scheduled assessments remain unconfigured.
