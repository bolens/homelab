# Nextcloud – personal cloud storage

[Nextcloud](https://nextcloud.com/) is a self-hosted file sync and sharing platform with support for calendar, contacts, tasks, and many apps. This stack runs Nextcloud behind Caddy with Postgres and Redis.

**Website:** https://nextcloud.com/  
**Docs:** https://docs.nextcloud.com/server/latest/admin_manual/  
**Docker image:** https://hub.docker.com/_/nextcloud  

## Quick start

1. **Environment**
   - From this directory: copy `stack.env.example` → `stack.env`.
   - Set:
     - `POSTGRES_PASSWORD` – strong DB password,
     - `NEXTCLOUD_ADMIN_PASSWORD` – initial admin password,
     - `NEXTCLOUD_TRUSTED_DOMAINS` – your public hostname (e.g. `nextcloud.yourdomain.com`).
2. **Deploy**

   ```bash
   docker compose up -d
   ```

3. **Access**
   - Nextcloud listens on port `80` inside the container.
   - Put it behind Caddy on the `ingress-sensitive` network, e.g.:
     - `https://nextcloud.yourdomain.com` → `nextcloud:80`
   - Open the URL and log in with `NEXTCLOUD_ADMIN_USER` / `NEXTCLOUD_ADMIN_PASSWORD`.

## Configuration

| Item        | Details                                                                      |
| ----------- | ---------------------------------------------------------------------------- |
| **Access**  | Via Caddy (reverse-proxy to `nextcloud:80`)                                  |
| **Network** | `ingress-sensitive` for Caddy + `mail-clients` for SMTP + default internal network for DB/Redis |
| **Images**  | `nextcloud:apache`, `postgres:16-alpine`, `redis:alpine`                     |
| **Storage** | `nextcloud_html` (app files/config), `nextcloud_data` (user data), `nextcloud_pg_data` (DB) |
| **Caddy**   | See [stacks/caddy/Caddyfile.example](../caddy/Caddyfile.example) for `nextcloud.yourdomain.com` → `nextcloud:80` |

## Email / SMTP (optional)

For notifications and password reset, configure mail in **Administration** → **Basic settings** → **Mail**:

- **Send mode:** SMTP
- **Encryption:** STARTTLS
- **Server address:** `smtp-relay`
- **Port:** `587`
- **Authentication:** none (leave user/password empty for the shared relay)
- **Sender address:** `nextcloud@yourdomain.com` (must match Postfix `ALLOWED_SENDER_DOMAINS`)

Ensure Nextcloud and Postfix are on `mail-clients`. For **internal-only** (Mailpit): deploy [stacks/postfix](../postfix/README.md) and [stacks/mailpit](../mailpit/README.md) with `RELAYHOST=mailpit:1025`. See [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## E-signatures (optional)

- **LibreSign** – Install from the Nextcloud **Apps** store ([LibreSign](https://libresign.coop/)); configure trusted domains if you add another hostname in Caddy.
- **Standalone signing** – [DocuSeal](../docuseal/README.md) if you want PDF signing without Nextcloud.

## Notes

- Configure additional apps, external storage, and clients using the Nextcloud admin UI.
- For large deployments, consider separate Redis configuration, object storage for primary/secondary storage, and tuning PHP settings as described in the Nextcloud admin manual.

## Per-user document storage

Nextcloud stores private files under `<data-root>/<user-id>/files/`. A deployment
can bind the data root to a separate, existing host directory at
`/var/www/html/data` and keep the application and database on their own storage.
This layout applies to existing and new accounts. Nextcloud permissions control
access to each home directory and to shared files.

Nextcloud Office uses the same file store. Collabora reads and saves documents
through Nextcloud’s WOPI endpoints, so Collabora needs no copy or bind mount of
the user directories. Access these files through Nextcloud or WebDAV so changes
remain consistent with Nextcloud’s file index, versions, and permissions.

## Moving an existing deployment

Keep the Nextcloud data directory at its original path inside the container and
preserve its marker, hidden files, and ownership. Compare the final source and
destination file trees by checksum while the source writer is paused.

Inspect the active database role from Nextcloud’s native configuration. An
initialized instance may use a separate application role with credentials that
differ from the PostgreSQL bootstrap account. A database-only dump does not
carry cluster roles. Before starting Nextcloud on the destination, restore or
recreate the active role and preserve ownership of the application database
and objects. Confirm that `occ status` can connect using the restored native
configuration before changing ingress.

## Upgrade recovery checks

An HTTP 200 from `/status.php` does not establish application readiness. Require
`maintenance: false` and `needsDbUpgrade: false`, then verify `/login`, existing
users, shares and file records. Compare user-file hashes with the stopped-state
baseline. Follow [backup and recovery](../../documents/BACKUP-AND-RECOVERY.md)
before completing a pending database upgrade.

Talk's `25000Date20260923155555` migration can reject an already existing
`tta_throom_attendee` unique index. Compare its columns and uniqueness with the
installed migration, then rehearse rebuilding that index and resuming
`occ upgrade` on an isolated database restore. Verify Talk records and the recreated
index before applying the tested repair to the stopped live application.

A missing `federated_invites` table can also remain after an older Cloud Federation
repair removed an empty table now owned by Contacts. See the [upstream
issue](https://github.com/nextcloud/server/issues/64487). Rehearse the installed
Contacts migrations against the restored database and preserve existing migration
history. Restore any temporary debug setting before resuming service. Retain
application-specific indexes when reviewing schema warnings.
