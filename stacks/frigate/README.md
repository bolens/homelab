# Frigate

Frigate is a local network video recorder with camera detection and Home Assistant integration. The starter configuration has a disabled example camera and MQTT disabled. No host ports, hardware devices or privileged mode are required by the example.

1. Run `./prepare-stack.sh`. In Infisical, create a Frigate project and put a strong random `FRIGATE_JWT_SECRET` in `prod:/`. Stage it using the [shared helper](../../scripts/stage-infisical-stack-env.py) into an owner-only directory.
2. Run `docker compose --env-file stack.env --env-file /private/frigate/stack.env up -d`.
3. Use the generated native admin credential through a private channel and change it. Caddy should proxy authenticated port 8971 only. Verify native login and add a Cloudflare Access allow policy before publishing camera access.
4. Edit the preserved `config/config.yml` with the authorized camera stream and optional MQTT broker. Stage `FRIGATE_RTSP_USER`, `FRIGATE_RTSP_PASSWORD`, `FRIGATE_MQTT_USER` and `FRIGATE_MQTT_PASSWORD` as needed and reference them with Frigate's documented placeholder syntax. Test one stream before setting retention and enabling more cameras.

Preserve `config/` and its database, native accounts and settings. The `frigate_media` volume holds recordings. Size the disk and set retention before enabling recording. Protect recordings separately from routine app-data snapshots. The container checks its version API on the internal port. At ingress verify the login and authenticated live view.

[Frigate installation](https://docs.frigate.video/frigate/installation/) · [Camera configuration](https://docs.frigate.video/configuration/cameras/)
