# AdGuard Home

Network-wide DNS-level ad and tracker blocking. Run AdGuard Home on your Docker host as the primary DNS server for your LAN and expose the web UI via Caddy.

**Website:** https://adguard.com/adguard-home/overview.html
**Docs:** https://adguard-dns.io/kb/adguard-home/
**Docker image:** https://hub.docker.com/r/adguard/adguardhome
**GitHub:** https://github.com/AdguardTeam/AdGuardHome

## Quick start

1. From this directory, copy `stack.env.example` → `stack.env`. Set
   `ADGUARD_BIND_IP` to the Docker host's LAN address; DNS ports bind only to
   that address. Adjust `TZ` / locale if needed.
2. Start the stack:

   ```bash
   docker compose up -d
   ```

3. On first run, access the setup wizard via Caddy (e.g. `https://dns.yourdomain.com` or `https://adguard-home.yourdomain.com`) using the example site block in the Caddyfile. Complete the wizard and create an admin account.
4. Point your router or DHCP server to this Docker host's IP as the primary DNS server (port 53).

## Configuration

| Item        | Details                                                                                                     |
| ----------- | ----------------------------------------------------------------------------------------------------------- |
| **Access**  | DNS on `${ADGUARD_BIND_IP}:53/tcp+udp` and `${ADGUARD_BIND_IP}:853/tcp`; HTTPS UI via Caddy |
| **Volumes** | `adguard_conf` (YAML config, filters, settings), `adguard_work` (runtime data, stats)                      |
| **Network** | `ingress-admin`, shared with Caddy and other app stacks                                                         |
| **Env**     | Required `ADGUARD_BIND_IP`; see `stack.env.example` and `documents/ENV-VARS.md` for TZ/locale.             |

### Caddy

Add a site block in the main Caddyfile for the AdGuard Home UI, for example:

```caddyfile
adguard-home.home, adguard-home.local {
	tls internal
	reverse_proxy adguard-home:3000
}
```

For a public hostname (via Cloudflare Tunnel), use a placeholder such as:

```caddyfile
adguard.yourdomain.com {
	reverse_proxy adguard-home:3000
}
```

Then protect that hostname with Cloudflare Access as desired.

## Optional Infisical authentication cache

AdGuard keeps password hashes in its mutable native YAML configuration rather
than environment variables. Preserve the existing `users` section and passwords.
Store exact base64-encoded YAML fragments in a dedicated project's `prod:/` as
`ADGUARD_PRIMARY_USERS_YAML_BASE64` and `ADGUARD_SECONDARY_USERS_YAML_BASE64`.
A fragment contains the complete top-level `users:` section, including its hashes.
Import it privately without displaying values. Both instance keys are required.

Stage with an authenticated Infisical CLI into a private directory:

```bash
install -d -m 700 /private/adguard-secrets
python3 stage-infisical-auth.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --role primary --output /private/adguard-secrets/auth.json
python3 stage-infisical-auth.py --role primary \
  --check-cache /private/adguard-secrets/auth.json --config /private/adguard/AdGuardHome.yaml
```

The helper refuses existing output and checks the exact cached fragment against
native configuration without rewriting it. Add this check to the owning
maintenance command before lifecycle changes. Keep the cache mode 0600 and its
directory mode 0700. Native YAML must retain the required hashes for AdGuard to
start independently of Infisical. After an intentional account/password change,
update Infisical and stage a new verified cache before the next guarded restart.
Do not overwrite a newer native credential with an old cache.

Before an image or data change, quiesce and back up both configuration and work
volumes, restore-test them privately, then verify accounts, filters, DNS behavior
and statistics after deployment. Cache-only adoption does not modify those
volumes and does not require recreating AdGuard. Preserve existing backups.
