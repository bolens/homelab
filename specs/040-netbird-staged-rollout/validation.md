# Staged rollout validation

The authorized larger wave added ten application zones through the existing
private HTTPS gateway. Each new zone has one private A record, a 60-second TTL,
no search-domain setting and bounded distribution. The coordinator first used a
probe-only pilot, added the assessed phone, then promoted the zones to the
existing application group. No parent-domain override was introduced.

## Observed acceptance

- Assessed all 153 remaining ingress hostname candidates. These are hostname
  candidates, not a count of deployable or healthy stacks.
- Ten selected applications passed trusted private HTTPS, anonymous protected-API
  denial and authenticated reads with their existing native credentials.
- The restricted Linux probe received the private A answer and no AAAA address
  for all ten names. Its gateway route used the VPN interface. The same
  authenticated and anonymous API checks passed from its network namespace.
- The operator confirmed three representative applications and the private-only
  diagnostic on the phone after being asked to disable Wi-Fi and reconnect VPN.
  Packet headers observed on the gateway's VPN interface independently confirmed
  that phone's traffic reached private HTTPS during the test. The remaining
  seven applications have Linux evidence, not separate phone interaction tests.
- Independent public A/AAAA answers and public application responses matched the
  pre-wave baseline. Provider DNS records, tunnel and gateway container identities,
  start times and command hashes, and ingress source hashes were unchanged.
- All fourteen pre-existing zones, existing groups and policies, and peer identity
  sets were preserved. Only the operation-owned pilot group and ten new zones
  were added. No application container, route or gateway policy changed.
- The pre-change Restic recovery point restored its archive and native-client
  configuration hashes. An isolated PostgreSQL restore matched row counts and
  content across all 102 tables. Final recovery repeated these checks, restored all five SQLite databases with
  successful integrity checks, and verified both SSH directions and Tailscale.
  All eight restricted path/isolation checks passed after resumption.
- `make validate` passed. The generated PostHog bundle was intentionally skipped.
  Existing optional-example warnings remain for Stoat and Unbound.

## Backlog and handoff

The private ledger records every candidate and its next gate. It distinguishes
protected-endpoint observations from completed authenticated checks, keeps
control-plane and identity names on hold, and retains connectivity/unavailability
failures for separate investigation. Protected-only and SSO-pending applications
were not included in this wave. Do not interpret a login page or a guessed
protected endpoint's rejection as completed authorization proof.

Private evidence includes original API objects, per-application assessments,
created zone and record IDs, effective distribution groups, public-path baselines,
mobile observations and exact rollback scope. Restore only operation-owned zone
and pilot membership changes. Keep existing public tunnels intact.

Use [the rollout guide](../../documents/NETBIRD-SPLIT-DNS-ROLLOUT.md) for later waves.
Read the current private ledger before claiming shared writer ownership. No
standing elevated API token is part of the deployment.

## Larger waves

The second wave added fourteen applications after per-application native
credential or session checks. All fourteen passed private DNS, VPN forwarding,
TLS, authenticated application responses and anonymous denial from the restricted
Linux probe. Some applications use an HTTP 200 login form or JSON error, so their
denial checks verified the application response as well as its status code.
Four representative applications and the private-only diagnostic were confirmed
on the phone. A later packet capture did not overlap those requests and recorded
no traffic, so it supplies no independent forwarding evidence for this wave.

The second wave preserved the prior twenty-four zones and brought the total to
thirty-eight zones, including the private diagnostic. Public DNS/provider records,
public responses, ingress sources and tunnel/gateway generations were unchanged.
Final recovery restored all 102 PostgreSQL tables with matching counts/content,
verified client/configuration archives and SQLite integrity, and passed all eight
path/isolation checks plus both SSH directions and Tailscale availability.

A third, twenty-application wave prepares application-scoped owner-only Authentik
forward-auth providers and a shared MFA authorization flow. Native policy checks
accepted the intended owner and rejected the unapproved principal. Existing
provider, application and flow fingerprints were unchanged. Before that change,
Restic recovery verified the full imported gateway configuration, 758 matching
certificate/key pairs and an isolated Authentik restore of all 230 public tables.
The gateway guard was activated after comparing complete public HTTP route
structure with generated group labels normalized. All twenty endpoints passed
anonymous and forged-identity-header denial, private A/AAAA, VPN forwarding and
trusted TLS checks. Public provider records, descendant-name boundaries, tunnel
and gateway generations and public application responses were preserved.

The initial owner test exposed missing callback registrations in all twenty new
proxy providers. The provider model creation had skipped the native serializer's
OAuth initialization. The failed phone pilot was withdrawn until the native
initializer populated the exact callback lists. A deterministic authorization
probe changed from HTTP 400 to admission into the login flow for all twenty.
The inventory of all 32 OAuth providers then found no empty authorization-code
callback lists. Original proxy-provider fingerprints were unchanged. The owning
producer and rollout guide now require native initialization and callback
admission checks before human tests.

The operator retried every application on the phone with Wi-Fi off and NetBird
reconnected, completed owner sign-in/MFA, and confirmed all twenty worked. Only
then were the zones promoted to the existing application group. Three waves have
added 44 application hostnames. The resulting 58 zones comprise 57 application
hostnames and the private diagnostic. The new integration credentials are
escrowed in the identity provider's production Infisical project with exact
read-back verification and disposable plaintext staging removed. Final recovery
restored all 102 NetBird tables with matching counts/content and all 230 Authentik
table counts with matching archive/dump hashes. Gateway recovery verified 758
matching certificate/key pairs. All eight path/isolation checks, both SSH
directions and Tailscale availability passed after resumption. All twenty exact
callbacks and public application paths passed again. Temporary enrollment and
operator-session material was removed after closure.

An additional prior-wave audit found all 38 earlier zones present and unchanged,
correct private A/AAAA answers and trusted TLS, preserved original policies and
unchanged ingress source hashes for the earlier 24 additions. Their independent
public-path checks passed again. The earlier two waves created no OAuth
providers, and the existing three proxy providers had populated callback lists.
