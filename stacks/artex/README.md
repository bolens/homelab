# ARTEX

[ARTEX](https://github.com/BaaRai/ARTEX) provides autonomous security testing for authorized targets. This stack builds on its Go application and PostgreSQL deployment.

Run `./prepare-stack.sh`, set `stack.env`, then deploy with `docker compose --env-file stack.env up -d`. Preparation preserves existing files and starts no containers. The application joins `ingress-sensitive` for Caddy and outbound access. PostgreSQL uses an internal network. No host ports, Docker socket or elevated privileges are required.

Build the upstream Dockerfile from a reviewed immutable Git commit, tag the image with that commit, push to your Harbor project and set `ARTEX_IMAGE` to the resulting registry digest. Upstream provides no maintained prebuilt image. Preserve the source commit and build log for later maintenance. Rebuild deliberately when upstream changes.

Store the database password, encryption key and optional model API key in a dedicated Infisical project at `prod:/`. Export to an owner-only delivery cache, verify exact read-back, and pass that cache using `--env-file`. Keep non-secret settings in a separate private input if needed. Preserve the accepted cache on fetch failures so offline recreation remains possible. Never source exported env files as shell code.

Configure the Caddy example with your hostname and route Cloudflare Tunnel to `http://caddy:80`. Use application login and complete the one-time `/setup` flow with the startup token. Keep the token private. Model configuration is available in the UI. The default request noise profile is quiet.

Persistent volumes hold PostgreSQL, task evidence and signing keys. Back up all three with the encryption key and deployment inputs using Restic. Quiesce application writers and dump PostgreSQL consistently, verify snapshot coverage and an isolated database restore before updates. Keep the prior image and compatible recovery point until application records and authentication pass acceptance. Never discard signing keys or encryption keys during upgrades.

Verify the login/setup UI through Caddy and the public hostname, database readiness and container health. Configure an authenticated account before running authorized tests. No security tasks are started by deployment.

For an existing Ollama deployment, optionally add an override attaching only the application to its external network. Set provider `ollama`, the internal Ollama URL ending in `/v1`, and an installed model name. Verify the model list from the application network before selecting it. This integration uses the existing inference service and needs no API secret.

For LiteLLM, attach the application to the proxy's external AI network and use provider `openai` with the internal base URL `http://litellm:4000/v1`. Create a dedicated virtual key restricted to the selected model aliases, store it as `OPENAI_API_KEY` in the ARTEX Infisical project, and export it to the accepted delivery cache. Verify authenticated model listing through the application network.

## Custom assessment skills

The `skills/` directory contains twenty-seven maintained skills for homelab ingress, browser sessions, OIDC integrations, container configuration, secret exposure, security-fix retesting and targeted security advisories. Copy this directory with the stack. Compose mounts each custom skill directory individually into `/app/skills`, preserving the image-provided skill inventory. Native ARTEX skill edits write back to these source directories after those mounts are active. Review those edits before committing them.

Enable a skill for the intended agents in ARTEX skill visibility settings. Installation and agent visibility are separate operations. Skill discovery and invocation do not authorize additional targets or changes beyond the task scope.

Keep the custom skill directories in configuration backups. With an existing container, source mounts take effect at its next Compose recreation. Skills added through the native API are available immediately in the current container.

The targeted advisory skills cover Node.js November 2026 HTTPS/HTTP2 issues, Node2Shell/Brotli CVE-2026-111497, Next.js SVG image optimization CVE-2026-96889 and n8n owner-account protection GHSA-q8rc-7m84-mfvj. Each skill includes its vendor source, version and feature prerequisites, evidence requirements and remediation retesting. The n8n advisory has a GHSA identifier in the reviewed vendor record. Verify current advisory details when running an assessment.

Additional advisory skills cover LiteLLM credential and administrator boundaries, Gitea repository-search owner data and repository initialization, Immich OAuth-state binding and SVG processing, and Authentik email MFA enrollment. The source files link the reviewed vendor advisories and require matching deployment versions, editions and enabled features before assessment. Preserve the distinction between a published CVE identifier and a GHSA advisory identifier.

Operational assessment skills cover Arch host security, NetBird isolation, Harbor registry trust, Infisical identity access, webhook trust and AI-agent/MCP boundaries. Host-level reviews use scoped inspection evidence or an explicitly authorized runner. The application keeps its existing container permissions when these skills are installed.

Java4Shell coverage is provided by `java4shell-base64-review` for CVE-2026-114938. It distinguishes vendor builds, CPU and effective JVM prerequisites, application decoder reachability, isolated reproduction, temporary mitigations and patch retesting.

The November advisory set also includes `php-november-session-review`, `nginx-november-memory-safety-review`, `imagemagick-delegate-policy-review` and `openssh-musl-authentication-review`. They require actual runtime/configuration prerequisites and controlled validation. ImageTragick2 uses CERT/CC VU#580079 as its broader identifier, with related product CVEs kept separate.

## Manual assessment setup

Register configured application URLs as inventory, then select exact test assets when creating a task. Task templates provide assessment goals and evidence requirements. Start assessments on demand. Agent-driven child tasks are enabled with per-spawn approval. Model profiles can share an inference route with separate output limits. Agent turn and time limits complement the per-task and per-intent token and turn budgets in `stack.env.example`.

The optional [interception policy](interception/README.md) adds bounded human approvals, sensitive-data review, tool coverage and template restrictions. Its manual task-request generator requires exact HTTPS origins and enables the native target gate. Enable Target Gate explicitly for tasks created in the UI. Custom rule coverage differs by agent, and declared-target checks do not provide universal subprocess egress isolation. Preserve the policy sources and PostgreSQL state in configuration backups.

## Optional Gotify task notifications

Native ARTEX webhook channels can send findings and finding-status changes to Gotify using an application token and a JSON body template. Set the public ARTEX base URL for working backlinks. Store the token in the ARTEX Infisical project and retain the encrypted native channel configuration as application state.

To add task completion and failure alerts, populate `observer-config.json.example` into an owner-only private file and set `ARTEX_OBSERVER_CONFIG`. Create `ARTEX_OBSERVER_STATE` on the intended application filesystem with mode 0700 and ownership matching `PUID` and `PGID`. Set the config file to mode 0600. Set `GOTIFY_HOSTNAME` to the existing Gotify HTTP route on the same Docker host's Caddy. The optional override resolves that hostname through Docker's host gateway, preserving hostname-based routing without an additional shared application network. Put the observer path and hostname inputs in a separate private `notifications.env` and deploy with `docker compose --env-file stack.env --env-file notifications.env -f docker-compose.yml -f docker-compose.notifications.yml up -d`. Include any additional operator-owned overrides required by the existing deployment. The observer uses the same reviewed ARTEX image, runs as the selected unprivileged UID with a read-only root filesystem and dropped capabilities, and reads task status every 60 seconds. It calls the native login and task-list APIs and sends outcomes to the dedicated Gotify application.

The current native API uses the ARTEX administrator credential for this observer. Deliver that credential and the Gotify token from Infisical into the private cache. The first successful inventory seeds historical tasks silently. Subsequent done/failed transitions are acknowledged and checkpointed individually. Unknown delivery outcomes can be retried and produce duplicate messages. Back up the observer cache and checkpoint directory with app data. Keep scheduling assessments as a separate operator choice.

Verify `python3 -m unittest discover -s notifications -p 'test_*.py'`, native notification test delivery, observer health and its checkpoint before relying on alerts. Use synthetic task snapshots to test completion and failure transport without dispatching a security assessment.

## Persistent custom tools

The optional [custom-tool service](tools/README.md) provides a scoped child-task launcher, curated service/version inventory, bounded Nmap/httpx/Nuclei profiles and a TLS/ingress inspector. Native definitions persist in PostgreSQL and the reviewed tools directory mounts read-only into an unprivileged broker using the same immutable ARTEX image. Deliver credentials through Infisical and preserve its private state directory with app data. Include docker-compose.tools.yml and its private tools.env inputs when deploying the optional service. It has no published port, host Docker socket or elevated privileges. Ingress examples remain unchanged.
