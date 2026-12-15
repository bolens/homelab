---
name: nginx-november-memory-safety-review
description: 'Assess the November 2026 NGINX memory-safety CVEs using deployed builds, effective modules, exact protocol hops and configuration-dependent reachability.'
---
# NGINX November memory-safety review

Review CVE-2026-123007, CVE-2026-123633, CVE-2026-121810, CVE-2026-123634 and CVE-2026-113425 on the selected owned services. These are often grouped as NGINX2Root. Inventory the running NGINX binary, vendor build/backport, image digest, loaded modules and effective configuration, including embedded NGINX or OpenResty distributions. Preserve unrelated configuration and credentials when collecting evidence.

The upstream fixes are in NGINX 1.30.7 and 1.31.9. Vendor products and distribution packages require their own patch evidence. Check each CVE's applicable version range and feature instead of treating every NGINX deployment as identically exposed.

## Trace the actual path

Map client, Cloudflare, Caddy, other proxies and application listeners separately. Public HTTP/2 or HTTP/3 support does not establish the protocol reaching NGINX. Test a direct origin only when that origin is explicitly in task scope. Use ordinary connections and supplied configuration to establish listener and module reachability.

Evaluate each advisory separately: HTTP/2 flow control for CVE-2026-123007; HTTP/2 use-after-free for CVE-2026-123633; HTTP/3 for CVE-2026-121810; resolver response processing for CVE-2026-123634; and the mail proxy module for CVE-2026-113425. Read the linked feature-specific vendor advisories, especially resolver/subrequest and proxy conditions. A compiled module alone is not an active path.

## Controlled validation

Start with build and configuration review. Match each proposed test to an observed active feature and a permitted network vantage. Keep benign protocol verification separate from memory-corruption reproduction. Do not infer exploitability from a banner or a generic scanner label.

Use an isolated, image-matched instance with synthetic backends and finite resource budgets for malformed HTTP, QUIC, DNS or mail reproduction. Any live availability-impacting test needs explicit task approval. Do not disable ASLR or other protection on a production host to make reproduction easier. A worker crash supports an availability finding, not an automatic remote-code-execution claim. Report the affected process privileges and any demonstrated controlled effect separately.

## Remediation and evidence

Apply the appropriate vendor image/package fix and restart the workers through the stack's recovery workflow. Feature-specific temporary mitigation covers only the corresponding path: disabling HTTP/2 is not a remedy for resolver or mail-proxy issues. Preserve a configuration and application-data recovery point before changing ingress or protocols.

Retest the loaded binary, each relevant listener, normal proxying and authentication, and the isolated regression. Report each CVE's build applicability, module/configuration evidence, actual protocol path, observations, mitigation coverage and result. Use inconclusive when the required path or patch state cannot be verified.

Reviewed November 19, 2026. Re-read upstream and product advisories before use.

- [NGINX security advisories and per-CVE ranges](https://nginx.org/en/security_advisories.html)
- [Red Hat feature-specific NGINX bulletin](https://access.redhat.com/security/vulnerabilities/RHSB-2026-019)
