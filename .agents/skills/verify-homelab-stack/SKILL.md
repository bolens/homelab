---
name: verify-homelab-stack
description: Verify an existing homelab stack from its documented hostname through ingress, application health, and monitoring. Use for read-only post-deploy checks, hostname regressions, and service acceptance in this Docker repository.
---

# Verify a homelab stack

Attach to the existing deployment. Read the repository's agent guidance, the
target stack's README, Compose and ingress example, and the relevant
[monitoring guidance](../../../documents/MONITORING.md). Read the matching
[feature](features/README.md) for the application endpoint and its expected
identity. Establish the intended hostname, expected authentication behavior, and
the Docker host before probing. Obtain actual names from the request or
permitted context. Keep live names and machine-specific values out of Git.

## Run the read-only checks

1. **Doctor.** Use bounded Docker reads for the named container and its
   required dependencies. Report state, health, and restart count using
   selected fields. Use the repository's configured Docker host or its
   documented Polkit access when direct local access is denied. Container
   health establishes one hop.
2. **Client path.** Send a bounded GET to the supplied HTTPS hostname using
   normal certificate verification. Record HTTP status and any redirect
   destination host and path. Strip query strings, fragments, cookies, and
   headers that carry authentication. Check destination identity before
   following redirects. An authentication redirect can prove the access gate
   responded and leaves the authenticated journey unverified.
3. **Origin and application.** Check the expected application health
   response directly, then query the existing proxy with the requested Host
   header from a permitted internal vantage. Verify a structured health value
   or other service-specific marker. Compare the proxy result with the backend
   response. A generic 200, empty body, or unexpected application redirect
   leaves that hop unverified.
4. **Monitoring.** Run the existing [monitoring smoke check](../../../scripts/monitoring-smoke-check.sh)
   on the monitoring host after inspecting its commands. Use the same
   authorized Docker transport for its Docker calls. Its loaded-job and rule
   checks describe the monitoring system. Find the exact service URL in
   Prometheus active blackbox targets. For a matching target, query its
   `probe_success` sample and record freshness and result. If the target is
   absent, report the coverage gap. If a container lacks the helper’s HTTP
   client, use an existing monitoring peer that can reach the same API and
   record the vantage. Leave monitoring configuration and alert state untouched.

Use `homelab-stack-triage`
when it is available from the host skill catalog and a failing hop warrants
deeper diagnosis. Keep this verification within read-only scope. Skip launch,
restart, configuration changes, account actions, and test writes. A blocked
transport or missing access is separate from an observed service failure.

## Evidence and cleanup

Record the UTC timestamp, intended route, vantage, status and service marker
for each tested hop, monitoring results, and unverified paths. Store a compact
sanitized receipt under `${XDG_STATE_HOME:-$HOME/.local/state}/homelab-private/verification/`
or the user's chosen private evidence directory. Remove temporary HTTP
headers, response bodies, shims and scratch files after checking the receipt.
