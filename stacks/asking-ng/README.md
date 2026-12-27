# Asking-NG

Self-hosted polling app: a React frontend and Node.js API backed by PostgreSQL.
It replaces the retired `asking` stack.

See [Retired stacks](../../documents/RETIRED-STACKS.md) for the stacks this repository no longer ships.

This directory holds only the deployment: Compose, environment and ingress
examples, metadata and preparation. The application is developed in its own
private repository. `clone-repo.sh` checks out a pinned revision of it into the
ignored `repo/` directory, which Compose uses as the build context. Never edit
`repo/`; make changes in the application repository and move the pin.

## Setup

1. Run `./prepare-stack.sh`. It creates `stack.env` and `caddy_snippet.conf`
   from the examples if they are missing, and copies `stack.env` to `.env`.
2. Set the required secrets in `stack.env`:

   | Variable | How to choose it |
   |---|---|
   | `POSTGRES_PASSWORD` | `openssl rand -hex 32` |
   | `JWT_SECRET` | `openssl rand -hex 64`; a weak or missing value stops the API at startup |
   | `ADMIN_TOKEN` | `openssl rand -hex 32`, distinct from the others; protects `/admin/*` |

   The other keys and their defaults are documented in `stack.env.example`.
3. Replace the placeholder hostname in `caddy_snippet.conf` and reload Caddy.
4. Check out the source and deploy:

   ```bash
   ASKING_NG_REPO_URL=<asking-ng clone URL> ./clone-repo.sh
   docker compose up -d --build
   ```

5. Verify: `docker compose ps` shows the services healthy, and
   `docker compose exec asking-api wget -qO- http://127.0.0.1:3001/ready`
   returns a `2xx` response.

Caddy routes `/api/*` to `asking-ng-api:3001` and everything else to
`asking-ng-frontend:80`. The API is not published on the host.

## Upgrading

1. Choose the application revision to deploy and set `REVISION` in
   `clone-repo.sh` (or pass `ASKING_NG_REVISION` for a one-off build).
2. Compare that revision's `docker-compose.yml`, `stack.env.example` and
   `caddy_snippet.conf.example` with the copies here and carry over changes.
   The copies here differ deliberately in their build context (`./repo`) and
   healthcheck timing.
3. Run `./clone-repo.sh`, then `docker compose up -d --build`. The API applies
   database migrations on startup; back up `asking_ng_pg_data` first.

## Data

`asking_ng_pg_data` holds the PostgreSQL database (user accounts and poll
responses) and is backed up weekly at high priority. `asking_ng_runtime_env`
holds settings changed through the admin interface.
