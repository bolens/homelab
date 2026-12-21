# NetBird split DNS rollout

[Documentation](README.md)

Use this procedure when adding an application to private NetBird access while
keeping its existing Cloudflare Tunnel path. It also defines the handoff between
agents working on ingress, DNS, access policy and validation. This guide does
not authorize a live deployment. Follow [AGENTS.md](../AGENTS.md) for operational
authorization and [backup and recovery](BACKUP-AND-RECOVERY.md) before mutations.

## DNS and authentication contract

| Client path | Application hostname | Request path |
| --- | --- | --- |
| Public resolver | Existing public Cloudflare answer | Cloudflare Tunnel and its configured Access policy |
| DNS-managed NetBird peer in the application group | Private gateway address | NetBird resource policy, private ingress and application authentication |
| Peer outside the distribution group | Existing resolver answer | Existing public path, if that path is allowed |
| Peer with NetBird DNS management disabled | Existing host resolver answer | Existing host DNS ownership remains in effect |

NetBird custom zones distribute private answers to selected peers. They do not
edit public DNS or Cloudflare Tunnel configuration. See the upstream
[custom zone contract](https://docs.netbird.io/manage/dns/custom-zones).
Zone distribution controls discovery. Resource and peer policies control access.

A direct private connection bypasses Cloudflare Tunnel and Cloudflare Access.
Before rollout, establish application authentication or an authentication gateway
on the private ingress. An application protected only by Cloudflare Access is
not ready for this change until its private authentication path is defined and
verified. Preserve the public path's protection independently.

Use a zone boundary at the selected application hostname, such as
`notes.example.com`, with an explicit A record for the private gateway. Inventory
any descendant names before using that boundary. Avoid a parent-wide
`example.com` override that could shadow unrelated services or identity endpoints.
Keep peer DNS under a distinct child such as `peers.vpn.example.com`, separate
from the management hostname `vpn.example.com`.

The same application hostname can use a publicly trusted certificate on both
paths. Verify the private gateway actually serves that hostname and certificate.
A private-CA `home.arpa` name requires client trust and is not equivalent to a
publicly trusted application name on an unmanaged phone.

## Applications that need a private authentication gateway

An application that relies on Cloudflare Access can use an Authentik proxy
provider in forward-auth mode on its private ingress. Use an application-scoped
provider when access rules belong to that application. Bind the intended user or
group explicitly and verify the policy accepts that principal and rejects an
unapproved principal. Preserve existing providers, flows, users and outpost
membership when adding the new objects. Record every created object for rollback.

Use the native provider creation/update path so generated OAuth settings and
callback registrations are initialized. Compare the exact redirect URI emitted
by each outpost with its registered callback list, including any fixed query
parameters, before a human sign-in test. An anonymous-denial probe alone cannot
detect a missing callback registration.

Apply the guard to the actual private HTTPS route. First inspect the tunnel's
upstream scheme and listener. When the public tunnel uses a separate HTTP route,
that route can retain its existing Access policy and backend configuration.
A tunnel that uses the same HTTPS listener needs a different ingress design to
preserve its public behavior. Compare compiled routes and public responses.
Generated route-group labels may change during adaptation. Compare their
relationships consistently rather than treating a label number as behavior.

Remove caller-supplied identity headers before forward authentication. Forward
the outpost callback paths to the configured outpost and pin the forwarded host
and scheme to the intended origin. Do not copy identity claims into an application
unless its trusted-header contract requires them. A successful authentication
check must continue to the existing application handler. Never add an anonymous
path exception to make a UI or API check pass.

A shared authorization flow can require MFA with an explicitly chosen freshness
window. This does not widen application permissions or change other providers'
flows. Native clients and API callers need their own assessed authentication
path. A browser-only guard can interrupt a client that cannot complete SSO.
Keep such integrations out of the wave until that path is verified.

For this kind of wave, retain anonymous and forged-header denial evidence,
per-application policy results and legitimate owner access through the private
gateway. Use a private-only checklist to batch human client checks when useful.
Keep application availability, owner authorization and mobile resolver evidence
separate. Perform recovery quiescence after the human test window ends.

## Retiring Cloudflare Access behind the guard

Once the private guard works, the same Authentik provider can protect the
public tunnel route so Cloudflare Access no longer gates it a second time.
Several parts of this design look redundant or unusual. Keep them unless the
whole handoff is reversed.

**Guard first, inside `route`.** Caddy orders `redir`, `handle` and
`handle_path` ahead of `route`. An imported guard snippet is a `route`, so a
site with a top-level `handle` or `redir` would skip it. Wrap the entire site
body in one `route { import <guard>; ... }` block, for both the `http://` tunnel
site and the private HTTPS site. Audit every guarded site for top-level
directives that sort before `route` after any edit.

**Path exceptions mirror former Access bypasses only.** The
`netbird_private_owner_auth_except <paths...>` snippet leaves listed paths
unguarded. Use it only for paths that already bypassed Access, such as
DNS-over-HTTPS (`/dns-query`), public share links or a service-token health
check. Verify that the exception still reaches the application's own
authentication.

**Remove connector-address gates.** Tunnel-only sites used
`remote_ip <connector address>` with a 403 fallback so LAN clients could not
skip Access. These fail closed whenever the connector container is recreated
and receives a different address, which silently blocks every user. The
in-Caddy guard covers LAN callers, so drop the gate when the guard is added.
Never copy such a gate into the private HTTPS site.

**Drop tunnel JWT validation before bypassing Access.** A tunnel ingress rule
with `originRequest.access.required` rejects requests without an Access JWT.
An Access bypass issues no JWT, so remove that setting first. Do the same for
Caddy matchers on `Cf-Access-Jwt-Assertion`. Restore both if Access is
re-enabled.

**Bypass instead of deleting.** Add one reusable policy that bypasses everyone
at precedence 1 to each Access application whose hostnames all redirect
anonymous requests to Authentik. This keeps the application's audience tag and
settings, and rollback means removing that policy. Keep Access on applications
that still include an unguarded hostname, on group-scoped applications until
every member has an Authentik account, and on path-scoped applications.

**Bring routes from a second host's tunnel under the guard.** A route published
by another host's connector and proxy cannot use the gateway's forward-auth.
Point its public DNS at the guarded gateway's tunnel. The gateway reaches the
other host through a LAN relay that accepts only the gateway's source address.
That relay is host-local operational state. Record it in the rollout record,
because a cleanup that removes it breaks both the private and public paths.

**Verify through the public edge explicitly.** A DNS-managed peer resolves
the application to the private gateway. Pin the public answer from an external
resolver, for example `curl --resolve host:443:<public-answer>`, when checking
the Cloudflare path. Confirm that the guard redirects anonymous and
forged-header requests, that the redirect URI returns to the same hostname
over HTTPS, and that every exception path still answers.

## Ownership and rollout record

App agents may prepare independent stack changes and collect read-only evidence.
One named coordinator owns shared live DNS, group membership, gateway policies,
Caddy reloads, DDNS and backup/reconnect windows. Agree on the writer and release
time before overlapping work. A handoff releases only the named surfaces.
Do not start new agents solely because this guide describes parallel work.

Keep one rollout record per application or small wave in the operator's private
operations area. Use placeholders in public examples. Record:

- Application, public hostname, public DNS/tunnel baseline and public Access policy.
- Private gateway, existing resource prefixes, required ports and routing peers.
- Private ingress configuration, certificate source and authentication behavior.
- Pilot peer IDs, platform/client versions, effective groups and DNS ownership.
- Zone, record, distribution-group and policy IDs, including pre-change values.
- Coordinator, surface owners, authorized scope and next permitted mutation.
- Verified Restic snapshot IDs, covered paths and isolated restore results.
- Acceptance evidence, rollback commands or API bodies, and unresolved checks.

Read the current live model before editing. Preserve unrelated groups, rules,
records, image pins and settings. When widening an existing distribution list,
preserve its current members and add only the approved group. SSO `auto_groups`
can change effective peer membership after re-enrollment, so inspect the actual
peer and identity before granting or migrating access.

## Stages and promotion gates

| Stage | Action | Gate before promotion |
| --- | --- | --- |
| 0. Baseline | Inventory DNS, ingress, authentication, policy and existing access. Verify the recovery point. | Public path and independent administrative access work. Backup coverage and restore checks pass. |
| 1. Prepare ingress | Configure the hostname and trusted TLS on the private gateway. Prepare narrow resource and self-access rules. | Private TLS, application behavior and authentication pass before DNS distribution. Unrelated ingress stays healthy. |
| 2. Pilot | Distribute the application zone to a dedicated pilot group. Add only assessed client IDs. | Private DNS, actual VPN forwarding, application access and expected denial pass on the pilot platform. |
| 3. Platform checks | Add representative mobile and desktop clients one platform at a time. | Each platform has its own evidence. A Linux container result does not establish iOS resolver behavior. |
| 4. Promote | Extend distribution to the approved application group in a bounded wave. | Recheck effective groups, DNS and application behavior. Existing public access and management/IdP resolution remain correct. |
| 5. Close | Update monitoring, owning docs, recovery coverage and the rollout record. Remove disposable enrollment material. | Final preservation/reconnect checks pass and ownership is explicitly released. |

If an application already has a zone, update that zone's distribution through the
coordinator. Do not create conflicting duplicate zones or replace a production
group with a pilot group. An existing gateway route does not automatically
authorize another service port. Prefer the current gateway resource and required
ports over a whole-LAN route. Services on a routing peer's own address may also
need narrowly scoped peer self-access rules. Check both TCP and UDP DNS.

Do not require a new application to run a NetBird agent when the existing
gateway and routed resource can serve it. Infrastructure clients that retain
their existing resolver must remain outside DNS-management changes. Keep DDNS
and certificate credential producers with their existing owners in Infisical.
New credentials belong to the relevant project and environment, with protected
runtime delivery and verified read-back. Keep VPN providers' projects separate.

## Acceptance evidence

For each gate, record timestamp, client ID/platform, network vantage point,
resolved address, expected result and actual result. Retain sanitized receipts
and private diagnostic material only while it is needed.

| Check | Required evidence |
| --- | --- |
| Public path | An independent public A/AAAA lookup and expected public application/Access behavior. A query inside NetBird does not establish public DNS behavior. |
| Private DNS | Query A and AAAA from a DNS-managed pilot. Confirm the intended private A answer and the intended AAAA result. A public IPv6 fallback can send requests through Cloudflare. |
| VPN forwarding | Confirm the selected route/interface and actual gateway forwarding. DNS alone does not prove the path. |
| TLS and application | Verify certificate trust, hostname, application readiness and authenticated behavior through the private gateway. A login page alone does not establish authorization boundaries. |
| Isolation | Test relevant forbidden administrative ports, unrelated resources and direct-LAN bypass from the restricted probe. |
| Control plane | Verify management and IdP A/AAAA answers, native management/signal connectivity and independent recovery access. |
| Mobile | With Wi-Fi off, test from the phone after configuration delivery and full service resumption. Record the actual browser error on failure. |
| Failover, when changed | Withdraw only the primary routing role, observe standby forwarding, test both DNS transports and verify failback. Restore the primary in a guaranteed cleanup path. |

Opening an app that also has a public tunnel is insufficient proof of private
access. Use a private-only diagnostic hostname or observe the resolved address
and actual forwarding. For a private-only diagnostic endpoint:

- Distribute its private record only to the intended group.
- Verify independent public A/AAAA lookups have no usable address.
- Serve a trusted certificate and a fixed, non-sensitive response over private HTTPS.
- Verify the public tunnel ingress cannot return that success response. For a
  tunnel using HTTP ingress, an explicit HTTP 404 is one possible implementation.
- Disable response caching. Test connected and disconnected behavior separately,
  and distinguish observed results from inferred isolation.

Application DNS caches, established connections and browser secure-DNS settings
can affect a transition. Reconnect or clear the relevant cache before repeating a
failed lookup. Collect evidence before changing shared resolvers. Do not infer a
mobile DNS fix from a public application response.

Schedule backup quiescence, routing withdrawal and other outages outside human
test windows. Confirm full resumption before requesting an external-client test.
If a test overlaps an outage, discard that result and repeat it after recovery.

## Rollback and handoff

On a failed gate, stop promotion. Remove only the new pilot membership or restore
the zone's previous distribution, records and enabled state. If the whole zone
is newly introduced, disabling its distribution can restore public resolution
without changing Cloudflare. Restore the recorded previous state when that is
insufficient. Recheck DNS after cache expiry and verify the public path.

Revert only operation-owned ingress and policy changes. Preserve unrelated
listeners, existing sessions, original identities and manually paused services.
Do not add an all-to-all rule or remove application authentication to make a test
pass. For missing or corrupt data, use the verified application-data recovery
point and prior compatible images under the repository recovery procedure.
Preserve normal Restic retention.

Use this handoff template with private values in the private rollout record:

```text
Application/wave:
Current stage and outcome:
Coordinator and released/retained write ownership:
Authorized next mutation:
Source/configuration revision or hashes:
Public DNS/tunnel/Access baseline:
Private ingress/authentication and resource ports:
Zone/record/group/policy IDs and previous values:
Pilot/platform evidence, including A/AAAA and forwarding:
User-observed results and checks still unobserved:
Verified snapshots and restore coverage:
Rollback procedure:
Current outages, pause markers and required cleanup:
Secrets references only; no credential values:
```

## Adding a stack to the rollout

Read the stack's README, Compose, environment example, metadata, preparation and
ingress examples, following their dependencies. Record its public and private
authentication requirements and required service ports. Apply the stages above
before adding it to the normal client group.

When changing a portable stack contract, update all affected contract surfaces
together and keep private host values out of Git. Preparation remains idempotent
and does not start services. Runtime-only DNS enrollment does not by itself
require changing a stack's image, networks or public ingress. Regenerate catalog
and topology output only if their owning source changes. Run focused validators,
then `make validate` under [CONTRIBUTING.md](../CONTRIBUTING.md). Delivery follows
[RELEASING.md](../RELEASING.md) and does not itself authorize a deployment.

The [security operations validation](../specs/039-netbird-security-operations/validation.md)
records the earlier acceptance evidence, including the correction from a public
application test to a private-only diagnostic. Treat that evidence as a dated
baseline. Read current private deployment records before another rollout.
