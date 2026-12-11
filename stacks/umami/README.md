# Umami

[Umami](https://umami.is/) is a self-hosted, privacy-focused web analytics dashboard. You add websites in the UI, embed a small `script.js` on pages you want to measure, and view traffic in Umami.

## Quick start

1. From this directory: `./prepare-stack.sh` (creates `stack.env` and `caddy_snippet.conf` from the `.example` files when missing). Postgres and the Umami app read **`stack.env` via `env_file`** only, no project `.env` symlink required.
2. Edit `stack.env`: set `POSTGRES_PASSWORD` and `APP_SECRET` (see comments in `stack.env.example`).
3. Replace hostnames in `caddy_snippet.conf` with yours (the committed `.example` uses placeholders only).
4. Reload Caddy so it picks up the snippet, then:

   ```bash
   docker compose up -d
   ```

**Portainer:** Add stack → paste `docker-compose.yml` → set the same variables from `stack.env.example` in the Portainer env UI (or upload `stack.env`).

## URLs and Caddy

- No host ports are published. The app listens on **3000** inside Docker; [stacks/caddy](../caddy/) reverse-proxies to `umami:3000` on the external **`ingress-public`** network.
- After `prepare-stack.sh`, edit `caddy_snippet.conf` and reload Caddy.

## First login

Umami creates a default administrator: **username `admin`**, **password `umami`**. Log in once and change the password under **Profile → Settings → Change password** ([docs](https://umami.is/docs/login)).

## Tracking other sites

In Umami, add a website to get a **Website ID** and script URL. For apps in this repo (for example [stacks/nodepad](../nodepad/README.md)), set `UMAMI_SCRIPT_URL` and `UMAMI_WEBSITE_ID` if the app supports it.

The tracker endpoint must be reachable from visitors' browsers (same hostname as your public site, or a dedicated analytics subdomain). The **admin dashboard** should stay behind Caddy and, if you use it, Cloudflare Access.

## Health checks

- `GET /api/heartbeat`, returns 200 when the app is up (used by the container healthcheck).

## Data and backups

- Postgres data lives in the **`umami_pg_data`** named volume. Include it in your backup strategy if analytics history matters.

## Links

- [Documentation](https://umami.is/docs)
- [GitHub](https://github.com/umami-software/umami)
- [Environment variables](https://umami.is/docs/environment-variables)

## Minimized public-site deployment

The maintained image is Umami 3.5.1. Sessions rotate daily (`SALT_ROTATION=day`);
provider telemetry and external calls are disabled. Session grouping still derives
from transient request metadata; cookie-free is not a guarantee of anonymity.
Keep identifiers, sensitive answers, arbitrary URLs and free text out of events.
Disable replay, heatmaps, identified sessions and raw error capture. Use an
explicit payload sender when an automatic tracker would capture too much.

For a new PostgreSQL 18 installation, mount the volume at `/var/lib/postgresql`.
**Existing operators:** this parent path differs from the older example. Do not
recreate an existing database against it until the actual data layout has been
backed up, restored in isolation and migrated under the PostgreSQL image's upgrade
instructions. A path edit does not migrate existing database files.

`caddy-public.conf.example` is an optional HTTP listener for an existing Cloudflare
Tunnel. Replace both hostname placeholders, import it once, validate the complete
Caddy configuration and reload. It accepts collection only from the two intended
HTTPS origins, removes credentials, suppresses city/region lookup and blocks public
shares and auxiliary collection endpoints. Keep the origin reachable only through
trusted ingress; its visitor-IP header must come from your connector. The login
page is public; analytics data requires Umami authentication. Change the default
admin password before enabling ingress. Store credentials and the 2FA encryption
key in your secrets manager; do not enable public dashboard sharing.

The example deliberately uses unknown country `XX` to prevent location database
fallback. It does not provide geographic reports. Browser/OS categories, coarse
screen and language groups, approved acquisition labels and bounded events remain
available. Never bypass browser privacy signals or blockers.

### Website-scoped retention

Set `RETENTION_WEBSITE_ID` to the intended website UUID and start the optional
`--profile retention` service. It runs `retention.sql` at startup and every 24
hours, deleting records older than 90 days only for that website. The transaction
removes expired dependent properties before their parents; recent records and
other websites remain. A session row is preserved while any current dependent
record references it. Daily session rotation plus the daily cleanup interval can
therefore retain a grouping row for roughly 92 days from its creation; event and
property expiry remains 90 days plus one cleanup interval. Missing/invalid scope or SQL errors fail the worker.
Its healthcheck requires a successful run within 25 hours. Monitor worker health;
a stopped worker cannot enforce expiry. Backups have their own expiry and may
retain historical records beyond live deletion. Before enabling collection,
verify the current backup policy and perform an isolated restore drill if keeping
analytics backups. Restoring an older backup requires cleanup before collection
resumes. Schema upgrades require a repeat of the scoped retention fixture.

The production deployment owner should keep an explicit private Compose source
and mode-0600 cache populated from Infisical, with unique project volumes. Do not
replace an existing deployment's environment or reuse a retired volume merely
because its container is absent. Preserve native users and website IDs on upgrades.

Focused ingress check (native Caddy, isolated synthetic upstream):

```bash
/usr/bin/python3 -m unittest discover -s stacks/umami/tests -v
```

For retention acceptance, run `tests/retention-fixture.sql` only in an empty,
disposable PostgreSQL database. It creates synthetic tables and checks expired
rows, current rows, another website, and an old session with still-current child
records. It then expires those children and proves the grouping row is removed.
The fixture includes the actual `retention.sql` twice. Never run the fixture
against the application database.
