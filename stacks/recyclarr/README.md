# Recyclarr

Recyclarr syncs selected Sonarr and Radarr quality settings. It runs as a one-shot job on `media-automation` and has no browser endpoint, published port or tunnel route.

1. Run `./prepare-stack.sh`. Set `PUID` and `PGID` to the owner of `config/`.
2. Store the existing Sonarr and Radarr API keys as `RECYCLARR_SONARR_API_KEY` and `RECYCLARR_RADARR_API_KEY` in the Recyclarr Infisical project's `prod:/`. Stage them with the [shared helper](../../scripts/stage-infisical-stack-env.py).
3. Review `config/recyclarr.yml`. Add only the desired profiles and custom formats. The example declares the endpoints without selecting managed profiles.
4. Run `docker compose --env-file stack.env --env-file /private/recyclarr/stack.env run --rm recyclarr` to preview. This reads current settings without applying profile changes.
5. Back up and restore-test Sonarr and Radarr state before an approved first write. Override the command with `sync` to apply the reviewed configuration. Keep the app-specific baseline and inspect the next preview for drift.

Keep the non-secret Recyclarr settings and their state under `config/` in the app-data backup scope. Rotate upstream API keys in coordination with the owning apps.

## Scheduled previews

Place the staged Infisical environment at `.env.infisical/stack.env` beside the Compose file. Schedule `run-preview.sh STATE_DIR METRICS_DIR` with the host scheduler. `STATE_DIR` is a private directory for the job log and lock. `METRICS_DIR` is the directory read by Node Exporter's textfile collector. Pass an absolute path to a standalone Compose binary as a third argument if Docker Compose is unavailable as a plugin.

The wrapper explicitly runs `sync --preview` with the locally available pinned image, with a 15-minute timeout. It writes `recyclarr_preview.prom` with the last status, last run time and last success time. The file holds no credentials. The [Prometheus uptime rules](../prometheus/uptime/README.md) raise `RecyclarrPreviewFailed` after a nonzero exit, and `RecyclarrPreviewStale` when no preview has succeeded for 14 hours. For two previews 12 hours apart, that allows for daylight saving changes and one delayed run. The private `preview.log` holds the most recent run.

Former deployments that pushed to Uptime Kuma can delete the `kuma.curl` file and the `RECYCLARR_KUMA_PUSH_TOKEN` key in the Recyclarr Infisical project's `prod:/monitoring` after the new alert is verified.

[Recyclarr Docker guide](https://recyclarr.dev/guide/installation/docker/) · [Preview command](https://recyclarr.dev/cli/sync/)
