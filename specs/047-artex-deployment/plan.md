# Plan

Own stack contracts under stacks/artex. Build upstream commit ac5e714eb69f869891ec2ca12fbcaebd265d1d7f, publish to Harbor, deliver secrets from a dedicated Infisical project. Preserve shared ingress settings. Record recovery evidence before shared configuration changes. Portable examples use placeholders and local app volumes.

## Custom skill persistence

Use ARTEX's native skill creation and visibility APIs with its existing Infisical-owned administrator credential. Preserve prior names and bindings. Add source directories to the existing per-skill Compose mount contract, keeping the same application image, database volume, signing keys, inference settings and networks. Verify a scoped Restic recovery point and isolated PostgreSQL restore before same-image recreation. Compare stable database records and original app-data files after startup, accounting explicitly for agent startup timestamps and SQLite shared-memory lifecycle files. Verify native content and visibility again after recreation, then remove database staging and disposable restores.

## Manual homelab application setup

Import exact hostnames from loaded Caddy configuration as configured inventory, with reachability assessed separately. Create manual templates and standard/compact profiles sharing the existing LiteLLM local-code route. Apply agent and hierarchical execution limits. Configure the native findings webhook for a dedicated Gotify application, and use an optional unprivileged observer for done/failed task transitions because native notification events cover findings. Deliver observer credentials from Infisical through an owner-only offline cache and persist acknowledgement checkpoints. Preserve manual task execution and avoid dispatching assessments during acceptance.

## Interception implementation

Own public policy JSON, manual task-request generator and tests under stacks/artex/interception. Apply global rules and template changes via native APIs after a verified scoped Restic snapshot and isolated PostgreSQL restore. Built-in denial priorities remain above custom rules. Use the existing source revision for isolated Go matching and target-gate tests. Preserve existing template content and asset rules, appending only owned controls. The task generator emits JSON only and never dispatches a task. Native templates cannot persist target_gate, so every generated request sets it explicitly. No image, network, ingress or secret contract changes are required. Preserve disabled MCP servers and make agent-driven task spawning unavailable while assessments remain manual.

## Agent-driven spawning preference

The operator subsequently enabled agent-driven child tasks. Reconcile spawn_task to enabled with its existing Auto binding, preserve the per-spawn approval rule and update conflicting template text. Native spawn_task does not expose target_gate or template interception parameters. Leave scheduled assessments unconfigured and do not dispatch tasks during verification.

## Custom-tool implementation

Use an optional unprivileged broker service on the existing backend and a dedicated outbound network, running the existing immutable Harbor image. Read-only source and private configuration mounts hold the four implementations, reviewed Nuclei baseline templates, exact owned origins and a curated metadata inventory. Native HTTP tools send a structured payload to fixed broker endpoints using an Infisical-owned capability token in encrypted headers. A scoped parent goal and enabled Target Gate are required. Child creation uses native API options for exact blocks, Target Gate and finite limits. Scanners expose fixed Nmap/httpx/Nuclei profiles with bounded targets, time, concurrency and output. No generic command arguments or template URLs. Inventory uses a curated host metadata export without environment values or a runtime Docker socket. Preserve existing tool/skill bindings and built-in spawn capability, then verify the optional service and all four native records after recreation.

## Four November advisory skills

Maintain one SKILL.md per requested advisory family under stacks/artex/skills and add individual writable mounts. Verify recovery before native skill creation and same-image recreation. Use vendor-specific version checks, task scope, applicability and controlled validation rather than generic banner conclusions. Snapshot existing native skill text and tool configuration for preservation comparison. Verify all twenty-seven source files and bindings after recreation, then clean disposable recovery artifacts.
