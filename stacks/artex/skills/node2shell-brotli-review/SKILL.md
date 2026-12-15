---
name: node2shell-brotli-review
description: "Assess CVE-2026-111497 Node2Shell or Brotli2Shell exposure in owned Node.js services, including inbound and outbound decompression paths."
---
# Node2Shell and Brotli exposure review

Assess CVE-2026-111497 for the owned services and permitted network paths in the task. Record the running container image, actual Node version and available native Brotli library information. Inspect each application's runtime separately. A patched Node container does not establish the status of neighboring applications or other Brotli consumers.

Consult the official October 21 advisory. Node's security releases were 22.23.4, 24.22.1 and 26.12.1. Check the application's actual release line, bundled dependency and any vendor backport before deciding patch status. Prefer a later supported release that includes subsequent security fixes.

Trace whether attacker-controlled Brotli data can reach the native decoder. Review request-body decompression, uploads and archive or document processing, as well as outbound HTTP clients that automatically decompress downloaded responses. Serving Brotli-compressed static responses establishes an encoder path and does not alone establish vulnerable decoder reachability.

Use benign compressed fixtures with controlled content to verify an already identified decoding path. Record the request endpoint or outbound fetch route, content-encoding handling and observed result. A reverse proxy rule covering inbound bodies may leave outbound decoding paths reachable. Keep origin and proxy observations distinct.

The vulnerable native decoder can crash, corrupt memory or expose process data. Reproduce malformed-input behavior in a disposable instance with the same image and synthetic secrets. Run an invasive live reproduction only within an explicit task allowance for that impact. A crash demonstrates availability impact and does not by itself prove code execution.

Report version and library evidence, decoding-path reachability, observed impact and mitigation coverage. Retest with the corrected application image, including outbound-client behavior when applicable. Preserve production data and avoid retaining decompressed private payloads in shared findings.

[Node.js October 21, 2026 advisory](https://nodejs.org/en/blog/vulnerability/october-2026-security-releases)
