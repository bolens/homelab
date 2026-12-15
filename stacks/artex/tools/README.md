# Persistent ARTEX custom tools

Four native HTTP tools delegate to a private broker running the existing immutable ARTEX image:

| Tool | Bindings | Behavior |
|---|---|---|
| `homelab_spawn_scoped_task` | Auto | Preview or create a child with explicit Target Gate, inherited block rules, one exact origin, source-task inheritance and a 60–1800 second timeout. |
| `homelab_service_inventory` | Worker, Pentest, Retester, Auto | Read curated image references, image IDs, service associations and inventory capture time. |
| `homelab_bounded_scan` | Worker, Pentest, Retester, Auto | Fixed Nmap, httpx or local Nuclei baseline profiles. |
| `homelab_tls_ingress` | Worker, Pentest, Retester, Auto | Verified TLS and certificate metadata, one root HEAD response, security headers and redirect location. |

`broker.py`, `definitions.py` and `templates/` are the maintained sources. Native definitions and bindings persist in PostgreSQL. The broker mounts this directory read-only and does not edit skill files. Native tool-editor changes require review and export back into the definition source. All four tools use deferred execution and are included in the interception policy's explicit names and human-approval rules. Evidence redaction is not installed.

## Setup and recovery

Copy `tools-config.json.example` to an owner-only private cache. Deliver `ARTEX_ADMIN_PASSWORD` and a dedicated random `ARTEX_TOOLS_TOKEN` from the ARTEX Infisical project. Use the token as `broker_token` and inject the same value when calling `definitions.register(api, token)` through an authenticated native API adapter. Header values are encrypted by ARTEX and masked in native API responses. The administrator credential is only mounted in the broker, which currently needs it because ARTEX provides a single native account. No credentials belong in the source definitions or public examples.

Set `allowed_origins` to exact owned HTTPS origins and supply a curated `inventory` export. Inventory rows contain only selected container/image/state metadata, associated through loaded reverse-proxy upstream aliases. Exclude environment values and credential-bearing labels. An unmatched upstream is unresolved, and the capture timestamp must remain visible. This is a point-in-time export, not live host access. Refresh it explicitly through the host's normal administration transport.

Create `ARTEX_TOOLS_STATE` on the intended application filesystem with ownership matching `PUID:PGID` and mode 0700. Set the private config to mode 0600. Do not create paths over an absent remote mount. Put paths in a private `tools.env` and include the override:

```sh
docker compose --env-file stack.env --env-file tools.env \
  -f docker-compose.yml -f docker-compose.tools.yml up -d
```

Include all other active operator-owned overrides and env inputs. The service has no host port or Docker socket, drops all capabilities, runs as the selected UID with a read-only root, and uses bounded CPU, memory, processes and temporary storage. It joins the internal backend for ARTEX and a dedicated outbound bridge for target access. It is not attached to Caddy or the broader ingress network. Only the health endpoint is unauthenticated. Tool POSTs require the dedicated capability token.

Before deployment, verify a scoped Restic backup and isolated PostgreSQL restore covering the current database, configuration, signing keys, skill sources and existing app state. Preserve `ARTEX_TOOLS_STATE` and the private cache in future app-data backups. State records prevent repeated child requests after recreation. An ambiguous create response is retained as uncertain and never automatically retried. Inspect native tasks before resolving an uncertain operation. Restoring the state file can affect duplicate-request tracking, so reconcile native tasks after recovery.

## Invocation and limits

Every tool takes a single structured `payload` with `parent_task_id` and `origin`. The parent must have Target Gate enabled and an explicit final `Selected origins for this task only:` block, as emitted by the [manual task-request generator](../interception/README.md). The selected origin must be in both that block and the broker's owned-origin inventory. Missing scope is an error. There is no default root-domain authorization.

Execution tools default to `execute: false`. Preview the payload, then use `execute: true` after per-call approval. Child creation also needs an 8–64 character unique `request_id`, a `goal` and optional `timeout_seconds` (default 900, maximum 1800). Child scope narrows to one selected origin, retains parent block rules, blocks other configured hostnames and does not copy allow rules or target pins. Native API creation provides read-only source-task inheritance rather than the built-in spawn tool's `parent_ref` relationship.

The scanner `engine` is exactly `nmap`, `httpx` or `nuclei`. Nmap uses TCP connect and light version detection on only the origin port, a checked IP, one retry and a 60-second host bound. httpx has one worker, two requests/second, a five-second request timeout and no fallback or redirect-following flags. Nuclei uses only the maintained single-request informational baseline template, one worker and two requests/second. Updates and Interactsh are disabled. Arbitrary flags, remote templates, code/headless/fuzzing templates, target lists and custom output paths are rejected. Add reviewed CVE templates deliberately with their applicability and fixture proof. [Nuclei execution controls](https://docs.projectdiscovery.io/opensource/nuclei/running) and [httpx flags](https://docs.projectdiscovery.io/opensource/httpx/usage) describe the underlying CLI behavior.

All subprocesses use argument arrays, no shell, a minimal environment and a 75-second process timeout. Returned output is capped at 128 KiB. Two broker requests can run concurrently. TLS inspection connects to a checked address while retaining the selected hostname for SNI and certificate validation. It sends one HEAD request and does not follow redirects. Link-local, loopback, multicast and unspecified destinations are rejected, including IPv4-mapped forms.

Nmap uses the checked IP. HTTP scanners resolve the selected hostname themselves, and these wrappers are not a firewall or a replacement for upstream tool interception and isolated runners. Inventory records do not prove reachability, runtime dependency versions or advisory applicability. Use bounded evidence to fill those gaps. The broker's fixed internal URL may itself need native target-gate approval as an infrastructure destination. Preserve its host/port rather than adding a broad internal-network exemption.

## Verification

Run `python3 -m unittest discover -s tools -p 'test_*.py'`. The scanner integration case is image-only: set `ARTEX_SCANNER_FIXTURES=1` in a disposable container using the deployed image and an isolated network. It runs all three binaries against a local TLS fixture. The host test run skips that case to avoid confusing the unrelated Python `httpx` CLI with ProjectDiscovery httpx. No production target or security assessment is needed for acceptance.

Verify all four native definitions, exact agent bindings, fixed endpoints, encrypted-header presence, broker health, mounted source hashes, state permissions and API invocation before and after service recreation. Use the native editor-test API with harmless scoped fixtures to exercise execution. Keep the verified recovery snapshot and compact receipts, then remove disposable fixture services, database restores and dump staging.
