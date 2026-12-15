---
name: nodejs-november-2026-review
description: "Assess Node.js November 2026 HTTPS and HTTP/2 CVEs against owned applications using runtime versions, protocol reachability and bounded validation."
---
# Node.js November 2026 security review

Use this skill for CVE-2026-123864, CVE-2026-123866 and CVE-2026-123874. Establish the task's owned application, origin and permitted network vantage. Record the actual Node executable version inside the running application container, image digest and relevant framework configuration. A build-stage Node version does not identify the runtime serving requests.

Read the vendor advisory linked below when using this skill. The November 11 fixes shipped in Node 22.23.5, 24.22.3 and 26.13.1. Match the affected release line and any distribution backport evidence. An unsupported runtime needs its vendor's patch evidence. Keep a version finding separate from demonstrated reachability.

Map each client-to-origin hop. Identify whether Cloudflare, Caddy or Node terminates TLS, and whether Caddy forwards HTTP/1.1 or HTTP/2. Public HTTP/2 support does not establish a Node HTTP/2 listener. Check direct origins only when the task includes them.

Assess these prerequisites from supplied source or configuration and ordinary requests. CVE-2026-123864 affects Node HTTPS with the documented response and body-handling sequence. CVE-2026-123866 concerns HTTP/2 stream teardown with backpressured writes. CVE-2026-123874 concerns HTTP/2 file responses using respondWithFile or respondWithFD on the affected release lines. Follow the vendor's per-CVE applicability details.

Begin with runtime and configuration evidence. Use a disposable isolated reproduction for malformed requests that may crash a process, corrupt memory or disclose another session. Testing availability impact against a live service requires explicit task authorization. Collect a controlled marker from test data if validating disclosure. Redact unrelated memory, credentials and response bodies.

Report the CVE, running image and runtime version, applicable handler, verified protocol path, patch or backport evidence and outcome. Use confirmed vulnerable only when the observed behavior supports it. An affected version with an unverified handler remains an exposure candidate. Retest normal application behavior after remediation and preserve original records.

[Node.js November 11, 2026 advisory](https://nodejs.org/en/blog/vulnerability/november-2026-security-releases)
