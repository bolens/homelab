---
name: homelab-ingress-audit
description: "Assess Caddy, Cloudflare Tunnel and VPN access boundaries for an explicitly scoped homelab application."
---
# Homelab ingress audit

Establish the application hostname, intended audience, authentication gate and permitted network vantage from the task. Use only the supplied owned hostnames and origin addresses. Record which public, LAN and VPN paths can actually be observed.

Trace DNS, HTTPS, tunnel routing, Caddy host matching and the application response. Inspect redirects before following them to a new host. Compare an application-specific marker at each reachable hop. An empty HTTP 200 response does not establish a working route.

For a service intended to require Cloudflare Access, compare the public gate with explicitly supplied origin and private routes. Use unauthenticated requests first. Check whether the same protected resource is exposed through an alternate owned hostname, HTTP listener or direct origin. A login page alone is expected public content. Prove access to a protected resource before reporting an authentication bypass.

When authorized to assess proxy trust, compare normal requests with benign forwarded-header variations. Confirm trusted proxy ranges from supplied configuration and distinguish spoofable client-IP metadata from authorization impact. Never invent a tunnel credential or broaden the target to a shared CDN address.

Record vantage, UTC time, requested host and path, status, redirect destination and a redacted application marker. Report unavailable private vantage points separately. Recommend the owning route, listener or access-policy change and a concrete retest. Configuration changes require their own task authorization.
