# Paperclip hostname

## Sub-features

- HTTPS hostname and access redirect.
- Caddy host routing to Paperclip on port 3100.
- Paperclip application health and PostgreSQL container health.
- Existing monitoring jobs and any hostname-specific probe series.

## How to get to it (user POV)

Open the authorized Paperclip HTTPS hostname. Determine whether the expected
first response is Paperclip's login or a configured edge login. Sending the
user to another application's hostname is a route failure.

## Driving it with curl and Docker

Use the [Paperclip README](../../../../stacks/paperclip/README.md),
[Compose health check](../../../../stacks/paperclip/docker-compose.yml), and
[Caddy example](../../../../stacks/paperclip/caddy_snippet.conf.example)
to confirm the contracts. Set `host` to the authorized hostname only.
Use bounded calls and replace the `docker` prefix with the documented
transport when required.

- Make non-following HTTPS GETs for `/` and `/api/health`. Inspect only status
  and a sanitized redirect destination. Follow a redirect only inside the
  approved verification boundary.
- Inspect the state and health fields for `paperclip` and
  `paperclip-postgres` using selected Docker fields. Query
  `http://127.0.0.1:3100/api/health` from the Paperclip container with its
  existing Node runtime. Compare that response with an internal Caddy request
  to `/api/health` carrying `Host: $host`. Check for equivalent health status
  and content. Check the root response for the Paperclip HTML title or a
  documented same-app redirect when route identity is unclear.
- Run the repository's [monitoring smoke check](../../../../scripts/monitoring-smoke-check.sh).
  Check the root and health URL in Prometheus `/api/v1/targets?state=active`
  under the existing blackbox jobs. Query `probe_success` for any match and
  record its timestamp and value. Report any absent target. An edge login returning a successful
  status can mask backend failure, so compare it with the origin evidence.

Run these commands using the selected Docker transport. The client call uses
verified HTTPS and leaves redirects unfollowed. Inspect a `Location` value
privately when it is needed to identify the gate.

```bash
curl --silent --show-error --proto '=https' --max-time 12 \
  --output /dev/null --write-out 'HTTP %{http_code}\n' "https://$host/"
docker exec paperclip node -e \
  'fetch("http://127.0.0.1:3100/api/health", {
    redirect: "manual", signal: AbortSignal.timeout(8000)
  }).then(async r => {
    const healthy = r.status === 200 && (await r.json()).status === "ok";
    console.log(r.status, healthy);
    if (!healthy) process.exitCode = 1;
  }).catch(() => process.exit(1));'
docker exec caddy curl --fail --silent --show-error --max-time 10 \
  -H "Host: $host" http://127.0.0.1/api/health | jq -er '.status | select(. == "ok")'
```

The `/api/health` body should identify a successful Paperclip health
response, such as `{"status":"ok"}`. Retain the status field rather than an
unfiltered body. Use Prometheus `timestamp(probe_success{...})` to confirm
freshness when a matching series is present.

## Gotchas

Access redirects may carry opaque query parameters. Keep them out of the
receipt. The public access gate verifies the client-facing hostname only
as far as that gate. A healthy origin verifies Paperclip behind Caddy.
Testing an authenticated browser journey needs an authorized session and
separate evidence.
