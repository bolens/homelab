# ConvertX pilot

Start after legitimate Infisical account access is working. Pilot the current
ConvertX signing value without rotating it. Keep Infisical's own bootstrap and
recovery credentials outside this system.

## Identity and source of truth

Create a dedicated project containing only ConvertX pilot secrets. Import its
existing `JWT_SECRET` into environment `prod`, path `/`. Use a private operator
workflow to read the value from the actual running app, never chat or Git.
Create a machine identity with the built-in Viewer role in that project, then
configure Universal Auth. Do not give it organization-wide read access or write
permissions. Check a read succeeds and a write is denied. Project isolation avoids
relying on plan-specific folder permissions.

Store its client ID/secret and project details using the shape in
`pilot-credentials.json.example` in an owner-only directory outside Git. Restrict
the file to mode 0600 and its directory to 0700. The HTTPS origin must present a
trusted certificate. Trust the intended local CA on Grove rather than disabling
verification. The identity credential is a bootstrap secret that still needs
protection and rotation outside the app container.

## Stage without changing the app

Run on the deployment host with Python 3. The helper exchanges Universal Auth
credentials for a token and reads exactly `JWT_SECRET` through the raw-secret API.
It creates a new mode-0600 raw env file and refuses to overwrite an existing file.
It rejects redirects, failed TLS, missing/short/multiline secrets and non-private
credential files. It never starts a container or writes to Infisical.
Requests identify the client as `homelab-infisical-secret-delivery/1.0` so a
reverse proxy can distinguish it from Python's default HTTP client. Keep the
proxy's authentication and TLS checks enabled.

```bash
python3 /path/to/checkout/stacks/infisical/stage-convertx-secret.py \
  --credentials /private/pilot/credentials.json \
  --output /private/pilot/convertx.env.candidate
```

Use a fresh candidate filename for each fetch. Do not use shell tracing, echo
values, source env files as shell code, or save resolved Compose output publicly.
The helper accepts printable ASCII values of at least 32 characters without
surrounding whitespace. `format: raw` preserves `$`, `#` and quotes literally.

## Adopt on the actual deployment

The portable example has an opt-in
[`docker-compose.infisical.yml`](../convertx/docker-compose.infisical.yml) override
that appends `infisical.env` after the existing env files. Docker Compose 2.30 or
later is required. Install the verified candidate at that path with mode 0600.
For a managed or generated Compose deployment, adapt the owning source on that
host instead. A local relay is not the app. Do not start a duplicate container
from this checkout.

1. Capture the running app's complete image, environment, mounts, networks, command,
   account/file baseline and deployment ownership privately. Preserve duplicate
   detection when comparing environment names.
2. Quiesce ConvertX, back up its configuration and complete persistent volume,
   restore to an isolated location, and verify all files and SQLite integrity.
3. Compare the fetched signing value with the running baseline. Refuse a mismatch.
   Remove an explicit `environment: JWT_SECRET` from the managed definition so it
   cannot override the appended env file. Preserve every other setting.
4. Render the actual effective Compose model privately. Verify it has the same
   image, data locations, networks, runtime options and complete effective env.
5. Recreate only ConvertX using the owning project/files, `--no-deps --pull never`.
   Verify its health, authenticated operation, account/file baseline, SQLite
   integrity and exact signing value. Do not rotate the secret during this check.
6. Verify another container recreation uses the local file without fetching from
   Infisical. Do not stop the shared manager just to simulate an outage. A host
   restart policy also reuses the stored container environment.
7. Record the result and remove only operation-created backup/restore copies after
   successful verification. Preserve pre-existing backups and the deployed secret
   file. If verification fails, restore the original config/state with its original
   image and prove recovery.

## Failure and rollback

Fetch failure leaves the deployed file and container unchanged. Do not turn a failed
fetch into an empty env file. File delivery is explicit, not an automatic secret
rotation service. Changing a file does not change a running container.

To abandon the pilot, restore the original configuration and its unchanged signing
value, then recreate only ConvertX and verify data/login again. For the portable
example, omit the Infisical override only after confirming the original `stack.env`
still has the same secret. Revoke the pilot identity when it is no longer needed.
