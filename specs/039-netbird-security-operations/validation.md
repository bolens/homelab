# Validation: NetBird security operations

## Scope and evidence

This specification preceded the security-operation changes. Runtime receipts and
credentials remain in the owning private operations directory, outside Git.
Public portable stack contracts and ingress examples are unchanged.

- Read-only API polling and eight isolated audit fixtures cover initialization,
  restart deduplication, bounded-history eviction, event classification, failure
  timestamps and absence of private identifiers in metrics.
- Twelve Prometheus alert rules pass the actual installed promtool. Existing
  email and Gotify routing is preserved; a correlated operational NetBird email
  was accepted by the relay, with no deferred or bounced delivery observed.
- An isolated monitor peer tests management, VPN routing, primary/secondary DNS,
  private resolution, TLS application access and denied administrative ports.
  A forced non-VPN route was rejected by the host boundary and then removed.
- The OS canary allowed a current kernel and denied an impossible kernel without
  granting SSH to the monitor. Temporary policy and posture were deleted.
- Current-user TOTP and WebAuthn enrollment were verified in Authentik. The
  NetBird-specific authorization flow requires MFA before consent; shared login
  defaults remain unchanged. The local recovery owner's enrollment remains manual.
- Auditor self-renewal returned 403. A protected rotation command successfully
  verified replacement reads/rejected writes, exact Infisical read-back and the
  real poller before revoking the predecessor. No unattended elevated token exists.
- A full recovery snapshot restored all 102 NetBird PostgreSQL tables with
  identical counts/content and matching native/client archive hashes. Independent
  Tailscale access remained available during VPN quiescence. A separate Authentik
  dump restored all 230 public table counts and verified its archive/dump hashes.
- User-confirmed mobile SSO enrollment was checked against the existing
  Authentik identity before restoring its mobile/app/exit groups. Its previous
  local identity was retained; no phone identity was deleted.

## Private path correction

The user correctly identified that a public Grafana response alone cannot
separate Cloudflare Tunnel access from VPN access. An additional private-only
DNS hostname now resolves solely for app clients. Its certificate-verified HTTPS
endpoint returns an exact diagnostic response; independent public A/AAAA lookups
have no address and HTTP tunnel ingress returns 404. Caddy's configuration and
all matching TLS certificate/private-key pairs were restored and verified before
and after the graceful reload. The monitor now performs eight path checks.
The user confirmed the private HTTPS confirmation on the re-enrolled phone with Wi-Fi off
and NetBird connected after full service resumption. A phone-specific
disconnected negative was not separately confirmed; independent public DNS
denial and HTTP-ingress 404 are recorded as separate evidence.

## Completion gates

Repository validation and focused Compose validation pass. The final recovery
run includes the user-confirmed phone group migration, private diagnostic DNS
record and final supplier versions together. All 102 PostgreSQL table
counts/content and archive hashes match. Required infrastructure, both active phones
and probe peers reconnected, eight path checks passed and normal SSH plus
Tailscale passed in both directions. All original peer IDs were retained,
including the offline local-auth phone identity.

Unattended token renewal is intentionally not installed: Auditor self-token
creation is forbidden by the deployed server. Verified rotation instead requires
a temporary, legitimately authenticated operator session; no persistent elevated
credential or MFA bypass is deployed.
