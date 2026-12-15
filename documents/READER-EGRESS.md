# Reader egress restrictions

[Documentation](README.md)

Article proxies and browser engines fetch user-supplied URLs. Their publisher rules and hostname filters do not establish an SSRF boundary. Whole-site SSO limits users, while a host egress policy limits destinations.

## Ownership and prerequisites

`scripts/render-reader-egress.py` renders two scoped nftables tables from private JSON. It does not inspect Docker or install anything. Policy installation is a separate authorized host operation. Use fixed MAC endpoint assignments in a private Compose override for every network attached to Ladder, Marreta, its browser, Readeck, Wallabag and shared FlareSolverr. Keep explicit IPv4 bindings where an IP-based exception requires them; FlareSolverr can use dynamic IPv4 with the MAC-based policy described below. Preserve all existing networks, aliases, image pins and unrelated settings. Include that override on every future recreation. Drop `NET_RAW` so the containers cannot forge source addresses. Keep `NET_ADMIN` unavailable.

Verify subnet capacity, address uniqueness, Docker bridge filtering and existing firewall ownership before installation. The policy uses native bridge and inet hooks, covering both same-bridge peers and routed destinations without changing global bridge filtering for unrelated workloads. Native bridge conntrack support is required. Check policy installation and verify actual denial from each container network context. IPv6 from protected MAC addresses is denied. Docker IPv6 being disabled alone is insufficient proof.

Private config fields:

- `source_ipv4`: statically bound protected container IPv4 addresses; dynamic endpoints are protected by their fixed MAC identities.
- `source_macs`: every statically bound protected endpoint MAC address.
- `deny_ipv4_cidrs`: special-use/nonpublic address ranges, every Docker bridge subnet, host addresses and operator-specific LAN/VPN ranges. Include nonstandard Docker ranges even if they use publicly allocated address space. Recheck this set when adding networks.
- `allow_tcp`: explicit source/destination/port objects for Ladder to shared FlareSolverr and Marreta to its private CDP browser. Do not allow broad private destination ranges.

The policy accepts established replies, permits only the declared new internal TCP connections, blocks new protected-source connections into denied destination ranges, and blocks new connections from protected sources to the Docker host itself. Other workloads and firewall tables are unchanged. Public web retrieval remains permitted.

```sh
python scripts/render-reader-egress.py --config /private/reader-endpoints.json \
  --output /private/reader-policy.nft
sudo nft --check -f /private/reader-policy.nft
```

After verified configuration backups, install the reviewed file privately under `/etc`, with a dedicated oneshot systemd service before Docker and a Docker dependency requiring that service. Apply only these owning tables. Never flush the global ruleset. Verify service enablement and the Docker dependency without restarting the Docker daemon. Retain rollback copies until denial, dependency reachability, public fetch and unrelated service checks pass.

## Acceptance and maintenance

From each actual fetch context, verify a controlled public page succeeds, a host gateway connection fails, an unrelated bridge peer fails, and RFC1918, link-local and IPv6 targets fail. Verify allowed solver/CDP connections separately. A timeout alone is weak evidence if the target was already unreachable, so correlate nft counter increases and use known-listening internal targets. Exercise redirects toward a listening private target and confirm refusal. Test the shared solver through its HTTP API as well as a raw network probe.

Endpoint identities and the firewall policy form one operational contract. Refuse a deployment if the candidate endpoints differ from the installed policy. Refresh policy before a new endpoint can fetch URLs. Re-audit denied ranges when Docker networks or LAN/VPN routes change. A future operator who omits the private override can invalidate protection, so preserve it in deployment ownership and recovery documentation.

Rollback removes only the owning tables and service/drop-in, restores the prior Compose ownership and configuration, and preserves all unrelated networking rules. Do not delete shared networks or volumes.

## Deployment and recovery files

An installed deployment keeps endpoint assignments in the ignored per-stack `docker-compose.reader-egress.local.yml`. Set `COMPOSE_FILE=docker-compose.yml:docker-compose.reader-egress.local.yml` in private `stack.env` and refresh `.env`, so ordinary Compose operations retain those bindings. Explicit `-f` invocations must include the override themselves. Include these ignored files in encrypted operational backups. The Ladder stack's ignored `reader-egress.local/` directory can retain the private endpoint manifest, rendered policy and systemd recovery copies. Runtime secrets remain in their existing private env files and Infisical.

Compare application records independently of SQLite's `sqlite_stat*` optimizer metadata. An application may refresh these statistics during an otherwise compatible startup. Preserve the original files and validate actual records plus database integrity before calling a data transition successful.

## Solver address allocation

FlareSolverr may use Docker-assigned IPv4 addresses with fixed per-network MAC
addresses. Fixed IPv4 addresses inside a shared dynamic allocation pool can be
reused by another container while the solver is stopped. Remove the solver's
`ipv4_address` entries from both the private override and the actual deployment
owner's Compose source; retain each `mac_address`. Never relocate another running
service to reclaim a stale solver address.

The renderer enforces IPv4 private-destination and host-input restrictions by
protected MAC as well as legacy source IP, and permits established replies by
MAC. For a protected reader sharing a bridge with FlareSolverr, an `allow_tcp`
entry can use `destination_mac` instead of `destination`, restricted to the
solver's protected MAC and API port. This keeps the exception valid after an
address change. Routed exceptions still require an explicit IP destination.
Remove only the solver's stale source IP entries when migrating it to MAC-based
identity. Keep all other reader identities and restrictions. Apply and verify
the new policy before starting a solver with dynamic addresses.

Verify public fetch, same-bridge private-peer denial, host denial, IPv6 denial
and authorized reader-to-solver access from the actual network contexts. Check
that the running MAC addresses match the persisted bindings. Keep the owning
Compose file and private override consistent so later manager redeployments
retain these identities.
