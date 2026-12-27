# BookStack – wiki and documentation

[BookStack](https://www.bookstackapp.com/) is a simple, self-hosted wiki for storing documentation in books, chapters, and pages. This stack runs BookStack with MariaDB behind Caddy. No host ports; access via Caddy.

**Website:** https://www.bookstackapp.com/
**Docs:** https://www.bookstackapp.com/docs/
**GitHub:** https://github.com/BookStackApp/BookStack
**Docker image:** https://docs.linuxserver.io/images/docker-bookstack

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set `APP_URL` to your Caddy hostname (e.g. `https://bookstack.yourdomain.com`).
   - Set `APP_KEY` to `base64:` followed by `openssl rand -base64 32` for a new installation. Existing installations must reuse their effective application key.
   - Set `MYSQL_ROOT_PASSWORD` and `MYSQL_PASSWORD` (e.g. `openssl rand -base64 24`).
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - BookStack listens on port `80` inside the container.
   - Put it behind Caddy on the `ingress-public` network, e.g.:
     - `https://bookstack.yourdomain.com` → `bookstack:80`
   - Default login: `admin@admin.com` / `password`, **change immediately** in Settings.

## Configuration

| Item        | Details                                                                     |
| ----------- | --------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `bookstack:80`)                                 |
| **Network** | `ingress-public` (for Caddy) + default (MariaDB)                             |
| **Images**  | BookStack 26.09.2 and LinuxServer MariaDB 11.8.9, both pinned by digest |
| **Storage** | `bookstack_data`, `bookstack_mariadb`                                       |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `bookstack.yourdomain.com` → `bookstack:80` |

To change `APP_URL` after install:
`docker exec -it bookstack php /app/www/artisan bookstack:update-url OLD_URL NEW_URL`

## Arcane

Create an Arcane project from this directory; set `APP_URL`, `MYSQL_ROOT_PASSWORD`, and `MYSQL_PASSWORD` in stack env. No host ports; use Caddy to expose the service.

## Upgrading to BookStack 26.09

BookStack 26.09 requires a nonempty application encryption key. Before upgrading,
verify the effective application `APP_KEY` and preserve it with the backup.
Compare the runtime environment with `/config/www/.env`. If they differ,
determine which key the application uses before supplying a value through
`stack.env`. Reuse that effective key; changing it can make encrypted data unreadable. Preparation preserves existing configuration
and does not generate or replace this key.

Stop BookStack before quiescing MariaDB. Back up both configuration/data volumes
and verify an isolated restore using the previous compatible images. Verify
users, books, chapters, pages, revisions, uploads and the application migration
after updating. Restore both volumes with the previous images on failure.

The current pins select BookStack 26.09.2 and the MariaDB 11.8.9 maintenance release. The MariaDB image uses LinuxServer's official Docker Hub mirror with the same verified image index as LSCR. This keeps the existing 11.8 database series. Verify the engine patch in the isolated restore before applying it to existing data.

When using Infisical or another secrets manager, stage a private local cache containing the existing `APP_KEY`, `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD` and `DB_PASSWORD`. Preserve their values and validate the complete Compose model before removing old env assignments. Application startup reads the staged cache without fetching secrets. Preserve the generated `/config/www/.env` as part of the application backup. The database health check runs an authenticated query with the application account and supplies its password through the child process environment. A successful server ping alone does not prove database authentication.

Changing `MYSQL_ROOT_PASSWORD` in deployment settings does not update the account in an existing MariaDB volume. To repair a mismatch, preserve the configured secret and application credentials, verify a complete backup and isolated restore, and rehearse the native account change using existing administrative access. Verify password authentication, application data, grants and unrelated accounts afterward. Do not delete the database volume to apply a password.
