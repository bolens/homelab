"""Public native tool definitions. Inject the Infisical-owned token at registration."""

DESCRIPTIONS = {
    "homelab_spawn_scoped_task": ("Create a scoped child assessment with Target Gate, inherited blocks, read-only parent context, "
        "a finite timeout and persistent duplicate-request protection. Preview first with execute=false. "
        "Use an exact origin from the parent's selected-origins block; execution needs per-call approval and a unique request_id."),
    "homelab_service_inventory": ("Read a curated host image/runtime inventory for one exact selected origin. "
        "Returns image references/digests and capture time. Does not access Docker, secrets or live host APIs. "
        "Missing associations and old snapshots are inconclusive version evidence."),
    "homelab_bounded_scan": ("Run a fixed Nmap, httpx or Nuclei profile against one exact parent-task origin. "
        "Nmap tests only the selected port, httpx has one worker and two requests/second, "
        "and Nuclei uses the maintained local baseline template only. No free-form flags or remote templates. "
        "Preview with execute=false; execution requires explicit per-call approval."),
    "homelab_tls_ingress": ("Inspect verified TLS, certificate expiry/SANs, root HEAD status, authentication challenges, "
        "security headers and redirect location for one exact parent-task origin. Connects to a checked resolved IP "
        "with hostname/SNI verification and never follows redirects. Preview with execute=false.")}


def definitions(token, base="http://tool-broker:8790"):
    common = {"parent_task_id": {"type": "string", "pattern": "^[1-9][0-9]*$"},
              "origin": {"type": "string", "description": "Exact HTTPS origin selected in the parent task"}}
    extra = {
        "homelab_spawn_scoped_task": {"goal": {"type": "string", "maxLength": 8000},
            "execute": {"type": "boolean", "default": False},
            "request_id": {"type": "string", "description": "Unique 8–64 character ID required for execution"},
            "timeout_seconds": {"type": "integer", "minimum": 60, "maximum": 1800, "default": 900}},
        "homelab_service_inventory": {},
        "homelab_bounded_scan": {"engine": {"type": "string", "enum": ["nmap", "httpx", "nuclei"]},
                                  "execute": {"type": "boolean", "default": False}},
        "homelab_tls_ingress": {"execute": {"type": "boolean", "default": False}}}
    result = []
    for key, description in DESCRIPTIONS.items():
        required = ["parent_task_id", "origin"]
        if key == "homelab_spawn_scoped_task":
            required.append("goal")
        if key == "homelab_bounded_scan":
            required.append("engine")
        payload = {"type": "object", "additionalProperties": False,
                   "required": required, "properties": {**common, **extra[key]}}
        result.append({"key": key, "kind": "http", "enabled": True, "deferred": True,
            "description": description,
            "agents": ["auto"] if key == "homelab_spawn_scoped_task" else ["worker", "pentest", "retester", "auto"],
            "schema": {"type": "object", "additionalProperties": False, "required": ["payload"],
                       "properties": {"payload": payload}},
            "exec": {"method": "POST", "url": base + "/tools/" + key,
                     "headers": {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                     "body": "{payload}", "timeout_ms": 120000, "use_recording_proxy": False}})
    return result


def register(api, token):
    existing = {tool["key"]: tool for tool in api("GET", "/api/tools")["tools"]}
    for tool in definitions(token):
        if tool["key"] in existing and existing[tool["key"]].get("system"):
            raise ValueError("Custom tool name collides with a native tool")
        method, path = ("PUT", "/api/tools/custom/" + tool["key"]) if tool["key"] in existing else ("POST", "/api/tools/custom")
        api(method, path, tool)
    return list(DESCRIPTIONS)
