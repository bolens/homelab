# Scrutiny – disk health / SMART monitoring

[Scrutiny](https://github.com/AnalogJ/scrutiny) provides a web UI and alerting for disk SMART metrics. It helps you monitor drive health and catch failing disks early.

**Website / GitHub:** https://github.com/AnalogJ/scrutiny  
**Docker images:** https://github.com/AnalogJ/scrutiny/tree/master/docker  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Adjust `TZ` if needed.
2. **Verify devices**
   - Edit `docker-compose.yml` and ensure the `devices:` list and `/dev` mounts reflect the disks you want Scrutiny to monitor. The default example exposes `/dev`, which may be more than you need.
3. **Deploy**

   ```bash
   docker compose up -d
   ```

4. **Access**
   - Scrutiny listens on port `8080` inside the container.
   - Put it behind Caddy on `ingress-admin` (e.g. `https://scrutiny.yourdomain.com` → `scrutiny:8080`).

## Configuration

| Item        | Details                                                      |
| ----------- | ------------------------------------------------------------ |
| **Access**  | Via Caddy (reverse-proxy to `scrutiny:8080`)                 |
| **Network** | `ingress-admin`; monitoring checks the HTTPS route through Caddy |
| **Image**   | Version and digest pinned in [docker-compose.yml](docker-compose.yml) |
| **Storage** | `scrutiny_config` (config), `scrutiny_influx` (metrics DB)   |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `scrutiny.yourdomain.com` → `scrutiny:8080` |

Scrutiny's configuration (alerts, notifications, thresholds) is stored in its config files under `/opt/scrutiny/config` inside the container. Those are persisted in the `scrutiny_config` volume.

## Deploying via Portainer

1. **Stacks** → **Add stack** → paste the contents of `docker-compose.yml`.
2. **Environment variables**: Add `TZ` (e.g. `America/Denver`) if not using shared.env.
3. Ensure the **ingress-admin** network exists.
4. Deploy. Scrutiny uses `privileged: true` for `/dev` access; ensure your Portainer host allows privileged containers.

## Notes

- This stack mounts `/run/udev` and `/dev` so Scrutiny can read SMART data from your disks. Review and restrict these mounts if needed for your environment.
- For email alerts and advanced options, see the upstream Scrutiny documentation. To use the shared **Postfix** relay, configure your SMTP host as `smtp-relay` and port `587` in Scrutiny's config. With **Mailpit** (internal-only), all alert emails appear in the Mailpit web UI.

## Optional Gotify disk-health notifications

Create a dedicated `disk-health` Gotify application. Merge
`scrutiny-notifications.yaml.example` into the private
`/opt/scrutiny/config/scrutiny.yaml`, preserving existing settings and destinations.
Preparation does not copy or enable these files. Install `gotify-notify.sh` in
that directory with executable mode 0700. Copy `gotify-curl.conf.example` to
private `gotify-curl.conf`, set the dedicated application token and authenticated
HTTPS Gotify hostname, and restrict it to mode 0600. Use the single `script://`
destination in the YAML example. Curl validates TLS certificates and reads the
header from its private file. Notification failures return a nonzero exit status.

Scrutiny's Shoutrrr sender prints its complete destination URL, including header
query parameters and application tokens. Do not embed credentials in that URL.
When migrating from such a sender, back up and verify both applications, rotate
the affected Gotify application token through its security API, and replace the
sender without creating another application or changing its ID/history. Confirm
the old token is rejected and the native test reaches the existing application.

Disable **Repeat Notifications** in dashboard settings to avoid reporting
unchanged failing measurements on every collector run. Preserve notification
level, attribute filters and SMART thresholds. Test with native
`POST /api/health/notify` and confirm the message in the dedicated application.
This endpoint uses a fake notification device and does not run a disk test or
persist a fake drive. It sends to all configured destinations, so review those
destinations before using it. Do not add duplicate disk-health senders elsewhere.

Before applying a restart, record the original image, device IDs and latest
metrics. Back up configuration, SQLite and the complete Influx volume with
writers quiesced. Restore copies in an isolated container using the same image,
without host devices, privileged mode, networking or published ports. Verify
device and metric readability. After configuration, compare device IDs, metric
records, dashboard settings and delivery, then remove only operation-created
backup and restore copies after acceptance.

## Collector reports no medium

A USB bridge can appear in `smartctl --scan` even when it has no accessible disk.
Check its current sysfs capacity, USB identity and `smartctl -i` result before
changing device types. `scsi error no medium present` with zero capacity means
the bridge is not presenting disk media. It does not establish whether the bay
is intentionally empty or its disk has lost power or connection.

Use the enclosure identity and USB port to check its bay, power and cable. A
targeted device rescan can recheck discovery without resetting the USB controller.
Do not format, initialize, run a destructive test or suppress this condition on
an enclosure expected to contain a disk. Do not permanently ignore `/dev/sdb`:
device names can change and that could conceal a different disk. Keep SMART and
collector-error notifications enabled until the hardware state is understood.

## USB SMART command compatibility

Some USB bridges expose attributes and error history but reject optional probes
included in `smartctl --xall`. Compare the full and standard command output for
that exact disk before changing collection. `collector-usb.yaml.example` shows a
per-device profile that retains attributes, extended error history and extended
self-test history without unrelated extended probes. Merge only its `commands`
field into the existing device entry in private `collector.yaml`. Preserve the
host ID, device type, allow-list, other devices and collection schedule. Check
the model and serial number first because `/dev/sdX` names can change.

Back up and verify the complete collector config and hub history before changing
live collection. Run the collector once after the change and confirm fresh metrics
arrive under the same device UUID. Compare attributes and error history with the
baseline. A nonzero smartctl exit code can still indicate real historical errors:
removing an unsupported probe must not clear media-health warnings or error logs.

SSD SMART attributes have model-specific meanings. Check the manufacturer's
definitions before treating a raw attribute as a count of HDD sectors or changing
its thresholds. A current overall SMART pass does not erase retired blocks,
reserved-space depletion, old uncorrectable errors or filesystem checksum damage.
Keep existing alerts while those conditions remain unresolved. Preserve quarantined
corrupt files and backup retention rather than deleting evidence to clear a scrub.
