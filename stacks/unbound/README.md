# Unbound

Unbound is a validating, recursive, caching DNS resolver for private DNS resolution in your homelab.

**Website:** https://nlnetlabs.nl/projects/unbound/about/
**GitHub:** https://github.com/NLnetLabs/unbound

## Usage

Unbound runs as a recursive DNS resolver on `dns-services`, providing fast and private DNS
for other containers and LAN clients. Point Pi-hole, AdGuard Home, or router DNS upstream to this
service. Configure through `unbound.conf` inside the `unbound_data` volume. Optional authenticated
control and Grafana monitoring are described below.

## Setup

1. Copy `stack.env.example` to `stack.env` (no required values).
2. Ensure the `dns-services` Docker network exists before deploying.
3. Customize Unbound configuration in the `unbound_data` volume after first start if needed.
4. Deploy: `docker compose up -d`

## Environment variables

No required environment variables. TZ/locale are provided by `shared.env`.

## Notes

- The local Alpine 3.24 image builds Unbound 1.26.2 from the official release
  archive and verifies its pinned SHA-256 checksum. It preserves the existing
  `/opt/unbound` configuration layout and UID/GID 1000. `unbound-control` requires
  `control-enable: yes` in `unbound.conf` to work.
- The container health check requires a successful local `cloudflare.com` A
  lookup with an answer and the DNSSEC authenticated-data flag. NXDOMAIN,
  SERVFAIL, empty answers, and unvalidated responses fail the check. Complement
  it with direct upstream probes in monitoring: a cached lookup alone cannot
  establish that an upstream is reachable.
- Resource limits: 128 MB RAM, 0.25 CPU, increase in compose for high-traffic environments.
- Container listens on the internal Docker network only; map port 53 explicitly if LAN access needed.

## Optional authenticated control and Grafana

Unbound has no bundled web UI. The optional maintained
[Let's Encrypt exporter](https://github.com/letsencrypt/unbound_exporter) reads
`stats_noreset` through certificate-authenticated control. Grafana provides a
read-only dashboard. It does not edit resolver configuration.

1. Back up and restore-test the existing resolver configuration and state. Update
   one resolver at a time while the other remains available.
2. Generate a distinct credential set for each resolver using
   `unbound-control-setup -d /private/control`. Keep the directory mode 0700 and
   all four files mode 0600, readable by the resolver account, UID/GID 1000.
   Preserve existing DNSSEC trust anchors. They are public DNSKEY records and
   must not be replaced with control keys.
3. Install the four files under `var/control` in the existing data volume. Merge
   `remote-control.conf.example` into the existing configuration. Preserve its
   DNS port, upstreams, ACLs, local records and other settings. For a different
   state layout, adjust all four certificate paths together. Validate with
   `unbound-checkconf` before restarting.
4. Set `UNBOUND_CONTROL_PATH` to the host directory containing those files and
   `UNBOUND_METRICS_BIND_IP` to a private monitoring interface. These are Compose
   interpolation inputs. Supply them with `--env-file` or the deployment manager.
5. Build and start explicitly:

   ```bash
   docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.monitoring.yml build unbound-exporter
   docker compose --env-file stack.env -f docker-compose.yml -f docker-compose.monitoring.yml up -d
   ```

The override publishes only TCP 9167 on the chosen interface. Restrict it to
monitoring clients with the host firewall. Never publish control port 8953. The
exporter shares the resolver's network namespace, connects to loopback and mounts
only its client key and the two certificates. Its pinned source build supports
Docker's native build architecture. The resolver image must include
`unbound-control-setup`, `unbound-control`, OpenSSL and a valid configuration.

Verify `unbound-control status`, `unbound-control stats_noreset`, rejection of a
client without a certificate, DNSSEC-valid answers and bogus DNSSEC rejection.
A successful process health check alone is insufficient. Test the configured
DNS port, which may differ between instances.

Add the job in `prometheus-scrape.yml.example` to the existing Prometheus config,
replace its private target placeholders, validate with `promtool check config`
and reload. Install `../grafana/provisioning_dashboards.example/json/unbound.json`
in Grafana's configured provisioning directory. Existing Grafana authentication
and data sources still apply. No Caddy route to Unbound or its exporter is needed.

## Optional Infisical control credentials

Store exactly `UNBOUND_PRIMARY_CONTROL_BUNDLE_BASE64` and
`UNBOUND_SECONDARY_CONTROL_BUNDLE_BASE64` in a dedicated project's `prod:/`.
Each value is base64-encoded JSON mapping the four filenames in
`stage-infisical-control.py` to base64-encoded PEM contents. Use a private import
workflow. Do not print the bundles or include them in Git.

With an authenticated Infisical CLI, stage one instance into a new directory:

```bash
install -d -m 700 /private/unbound-secrets
python3 stage-infisical-control.py --domain https://secrets.example.com \
  --project-id PROJECT_ID --role primary --output /private/unbound-secrets/control
python3 stage-infisical-control.py --role primary \
  --check-directory /private/unbound-secrets/control
```

The helper refuses existing output, unexpected files, invalid PEM and mismatched
or expiring key/certificate pairs. Staging never changes the resolver. Install the
verified files through the owning deployment workflow and compare every deployed
file with its staged cache before lifecycle changes. Keep the private cache for
restarts without Infisical. Treat control credentials as administrative access.
Rotate them only through a coordinated server/client update. Retain a verified
rollback image and matching configuration/state until DNS and data checks pass.
Unbound may reorder DNSKEY records or update tracking comments without changing
the trust-anchor record set.
