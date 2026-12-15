# Speedtest Tracker

Records internet throughput and latency from the Docker host using Ookla. This stack uses SQLite under `/config` and proxies port 80 through Caddy.

1. Run `./prepare-stack.sh` and set `APP_URL`, `TZ`, and the LinuxServer user and group. Set a sparse schedule appropriate for the connection or leave it empty until manual verification. Results are pruned after the configured number of days.
2. Store `APP_KEY` in the Speedtest Tracker Infisical project's `prod:/`. The value is `base64:` followed by 32 random bytes encoded in base64. Stage with the [shared helper](../../scripts/stage-infisical-stack-env.py).
3. Run `docker compose --env-file stack.env --env-file /private/speedtest-tracker/stack.env up -d`.
4. Change the initial admin login privately or behind a Cloudflare Access allow policy before making the tunnel hostname available. Verify `/api/healthcheck`, login and one test result.

Back up `/config` consistently and retain the original application key. Speed tests use WAN bandwidth and take place from the selected host.

[Speedtest Tracker Docker setup](https://docs.speedtest-tracker.dev/getting-started/installation/using-docker)
