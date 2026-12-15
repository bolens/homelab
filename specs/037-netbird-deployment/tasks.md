# Tasks: NetBird deployment

## Foundation

- [x] T001 Inspect stack contracts and native transport support; retain research in `research.md`.
- [x] T002 Resolve latest stable releases and pin images in `stacks/netbird/docker-compose.yml`.
- [x] T003 Verify Restic snapshot and isolated restored config before runtime changes.

## US1: Full client ingress

- [x] T004 Correct native h2c transport in `stacks/netbird/caddy_snippet.conf.example`.
- [x] T005 Resolve direct public endpoint placement: operator selected Grove and router forwarding.
- [x] T006 Deploy NetBird privately and verify dashboard, identity and native RPCs.
- [x] T007 Enroll administrator, publish ingress and verify native peers/relay/STUN through the WAN address.

## US2: Secrets and maintenance

- [x] T008 Store generated keys in a dedicated Infisical production project and verify read-back.
- [x] T009 Add private config staging and document startup/recovery ownership in `stacks/netbird/README.md`.
- [x] T010 Validate preparation preservation, failed secret delivery and isolated Compose rendering.
- [x] T011 Verify restart persistence and record private operational evidence.

## Final validation

- [x] T012 Run focused checks and `make validate`; record failures/skips below.
- [x] T013 Remove operation-owned restores/staging and retain compact recovery receipts.
- [x] T014 Confirm a native mobile client connects from an independent offsite network: owner verified private Grafana access on cellular.
- [ ] T015 Owner MFA enrollment and recovery-material storage explicitly deferred at the owner's request.

Dependencies: foundation preceded runtime changes. Endpoint placement gated public
ingress. Source research and release verification ran independently. Private
verification preceded public forwarding. The operator approved both router rules.

## Evidence

- Server 0.82.0 and dashboard v2.96.0 checked against official stable release APIs,
  pulled and deployed with immutable digests. Dedicated Caddy 2.11.9 on Grove.
- Public TLS issued successfully. Two isolated native agents connected to
  management and signal through the WAN hostname. STUN and relay were available.
- Forced-relay traffic: four packets each direction, zero loss. Agents were on
  Grove and Bamboo using WAN hairpin routing, not an independent offsite network.
- Normal owner OIDC authorization-code/PKCE login passed before and after restart.
  Initial bootstrap baseline after test cleanup: one account, one user, zero peers, zero setup keys.
- Removed two temporary clients, peers and one-use keys. Removed owner bootstrap
  stanza after login. Keys remain in Infisical and private local runtime config.
- Verified Restic snapshots cover complete Grove app data and configuration.
  Restored archive matched exactly; five SQLite databases passed integrity checks.
  Snapshot IDs and hashes are retained only in private receipts.
- Daily verified Restic backup at 04:10 America/Denver and five-minute DNS update
  timers are installed on the management host. Runtime startup is independent of
  both. Maintenance dependencies are recorded in the private operations guide.
- Eight focused Python tests and Ruff pass. Isolated preparation preserved four
  existing files, created private files and started no containers. Original
  Compose env-file paths rendered using public fixtures.
- `make validate` passed. Existing warnings concern optional Stoat and Unbound
  examples. Generated/external bundles remain skipped by the normal validator.

Public repository changes remain uncommitted alongside unrelated existing work.

## Native hosts, SSH and private integrations

- [x] T016 Enroll permanent native host clients with a range distinct from Tailscale, preserved peer identities and automatic startup.
- [x] T017 Enable JWT-authenticated native host SSH with explicit owner/local-user mappings; disable overlapping bootstrap all-to-all access.
- [x] T018 Verify successful host commands, forbidden root denial and preserved Tailscale access.
- [x] T019 Extend daily verified Restic coverage to both native clients, including Grove plugin flash and hot state; remove superseded container client.
- [x] T020 Build and test a private Enterprise runtime candidate against isolated restored data; require actual feature behavior rather than cosmetic dashboard availability.
- [x] T021 Publish accepted immutable artifacts to private Harbor, verify anonymous pull denial and deploy with preservation/rollback proof.
- [x] T022 Configure applicable integrations and monitoring; defer household onboarding until identities are supplied.

Native host evidence: both clients run upstream 0.82.0 alongside Tailscale with DNS management disabled. Native SSH authenticated commands succeeded on both actual hosts; root access to the non-root workstation was rejected. Recovery snapshots now include control-plane databases and native client identities; restored archive hashes and all five SQLite integrity checks passed. Current owner-created mobile peer is preserved. Private Enterprise deployment now uses the accepted Harbor artifacts; the portable public stack remains the upstream Community example.

- [x] T023 Enable Authentik OIDC with strict callback, TLS-verified private backchannel, administrator-only application access, Infisical client credentials and local-owner recovery.
- [x] T024 Verify browser SSO and exact provider subject before granting administrator and SSH group membership; preserve both existing identity and household deferral.
- [x] T025 Split TCP/UDP/ICMP into individual policies after discovering the API persisted only the first rule in a multi-rule submission.
- [x] T026 Restore native server connectivity after test-container PID collision and guard backup lifecycle against foreign PID namespaces.

SSO evidence: existing identity-provider database restored successfully with all 230 public table counts matching before provider creation. Browser login reached pending approval, then the verified owner identity reached the normal peer dashboard after approval. The current native server peer is connected again. PostgreSQL migration fixture preserves management, activity, proxy access and embedded identity records; seven Enterprise integration APIs pass and actual traffic events reach the receiver/enricher and query API. Production migration verified per-table row counts across management, activity, access and embedded identity stores. All baseline API identities and selected configuration fields were preserved. Live peer approval, scoped traffic/kernel settings and seven integration APIs persist; anonymous integration access returns401. The browser shows the functional controls. Final PostgreSQL restore verification is recorded separately below.

## Production acceptance and maintainability

- [x] T027 Preserve Community policies, split DNS, narrow HTTPS/DNS resources, optional guarded exit node and persistent key SSH through the database transition.
- [x] T028 Avoid management-apex DNS shadowing by using a nested peer zone; verify apex A and AAAA/NODATA, permitted peer resolution and hidden peers without broadening policy.
- [x] T029 Add one-minute public HTTPS monitoring, outage alerting and verified-backup age monitoring through existing collectors and alert receivers.
- [x] T030 Provide an exact-input private rebuild helper, frozen supplier closure, fail-closed upgrade instructions and immutable private publication receipts.
- [x] T031 Verify the final cold PostgreSQL recovery point in an isolated compatible engine, including all table counts/content digests and original-service resumption.

The temporary mobile-permission acceptance peer and revoked key were removed
after private application, DNS, denial, SSH and manual exit checks. Five
permanent peers remain. The exit container uses namespaced conntrack accounting.
Native host accounting requires a client restart after toggling kernel counters
when the tracker was already started. Traffic retention is48 hours.

External directory synchronization, MDM/EDR and third-party event destinations
need provider credentials before they can be configured. Authentik OIDC is
active. Authenticated generic HTTP delivery passed in isolation. Existing Caddy
ingress remains the hosted-application publication owner; no duplicate public
NetBird proxy deployment was added. Native iOS peers cannot host SSH servers.
Owner MFA/recovery-material enrollment remains an explicit manual action.

Final recovery: the restored cold PostgreSQL17 instance ran with networking
disabled. All102 application table counts and content digests matched. Both
archive hashes matched and the final helper resumed dependencies, native
clients and the firewall-guarded exit in order before recording success. The
production TCP pipeline reported71,716 bytes and343 packets. Private registry
artifacts deny anonymous pull. The exact-input rebuild completed for all three
components. Completed isolated containers, the tunnel and398MiB of extraction
and restore data were removed; required private suppliers and encrypted recovery
points remain. No Restic snapshots were pruned.

The subsequent SMTP alerting, additional app DNS and API-health identity work
was handed back to its owning chat after explicit release of the frozen API
window. Further changes require their own preservation evidence.

## Final peer preference and routing HA

- [x] T032 Make the administrator workstation the persistent default Control Center peer in a source-pinned private dashboard build; retain the selector and fallback for unavailable peers. Fresh-load, manual phone selection and reload behavior passed.
- [x] T033 Add a second individually configured routing peer with preferred/standby metrics100/200 and masquerade enabled. Keep the original two host resources and all existing policies unchanged.
- [x] T034 Verify standby HTTPS by observing its masqueraded LAN hop, then test both existing DNS targets over UDP and TCP, administrative-port denial on both hosts and failback. Add only port53 peer self-access rules for the secondary router's own DNS service.
- [x] T035 Remove only the temporary HA peer, its one-use key and its isolated container, preserving all five permanent peers and the separate exit stack.
- [x] T036 Complete the final extended recovery proof and recheck both native clients alongside Tailscale after resumption.

The private dashboard preserves the upstream runtime and vendor remote-desktop
assets, compiles all52 static pages and uses a guarded source archive/census.
Private Harbor publication verifies inherited runtime defaults, isolated HTTP
startup and anonymous manifest denial. Its actual registry digest is recorded
only in the private owning model and receipts.

Both routing peers are online. HA covers gateway forwarding; applications remain
dependent on their own hosting machines. Controlled verification withdrew the
primary routing role without stopping either native host or Tailscale. Direct
LAN bypass from the disposable probe was denied. The secondary forwarded HTTPS
and both DNS transports, while ports22/80/22222/3000 stayed denied on both host
resources. Restoring the preferred router restored normal access.

Final extended recovery passed with the current dashboard, HA routing records,
secondary DNS self-access policies, monitoring, SMTP and region/DDNS suppliers.
The network-isolated PostgreSQL17 restore matched all102 tables by count and
content digest. Native identities/IPs were preserved and both NetBird and
Tailscale were running online on both hosts after resumption. Normal SSH and
Tailscale pings passed in both directions. No full host reboot was performed.
