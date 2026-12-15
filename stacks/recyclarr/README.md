# Recyclarr

Recyclarr syncs selected Sonarr and Radarr quality settings. It runs as a one-shot job on `media-automation` and has no browser endpoint, published port or tunnel route.

1. Run `./prepare-stack.sh`. Set `PUID` and `PGID` to the owner of `config/`.
2. Store the existing Sonarr and Radarr API keys as `RECYCLARR_SONARR_API_KEY` and `RECYCLARR_RADARR_API_KEY` in the Recyclarr Infisical project's `prod:/`. Stage them with the [shared helper](../../scripts/stage-infisical-stack-env.py).
3. Review `config/recyclarr.yml`. Add only the desired profiles and custom formats. The example declares the endpoints without selecting managed profiles.
4. Run `docker compose --env-file stack.env --env-file /private/recyclarr/stack.env run --rm recyclarr` to preview. This reads current settings without applying profile changes.
5. Back up and restore-test Sonarr and Radarr state before an approved first write. Override the command with `sync` to apply the reviewed configuration. Keep the app-specific baseline and inspect the next preview for drift.

Keep the non-secret Recyclarr settings and their state under `config/` in the app-data backup scope. Rotate upstream API keys in coordination with the owning apps.

## Scheduled previews

Place the staged Infisical environment at `.env.infisical/stack.env` beside the Compose file. Configure a Kuma push monitor with a heartbeat interval longer than the schedule and its expected runtime. For two previews 12 hours apart, a 14-hour interval allows for daylight saving changes and a delayed run. Use zero retries to alert on the first missed heartbeat. Attach the desired notifications.

Store the push token in the Recyclarr Infisical project's `prod:/monitoring` as `RECYCLARR_KUMA_PUSH_TOKEN`. Render the push endpoint into an owner-only curl config whose `url` is the Kuma push URL. Keep that file in a private directory for the job log and lock. Schedule `run-preview.sh /private/recyclarr/kuma.curl` using the host scheduler. Pass an absolute path to a standalone Compose binary as a second argument if Docker Compose is unavailable as a plugin.

The wrapper explicitly runs `sync --preview` with the locally available pinned image. It reports success or a nonzero exit to Kuma, including a timeout after 15 minutes. Kuma detects missing runs by the absence of a heartbeat. The private `preview.log` holds the most recent run.

[Recyclarr Docker guide](https://recyclarr.dev/guide/installation/docker/) · [Preview command](https://recyclarr.dev/cli/sync/)
