# Gramps Web

A collaborative family tree with a Gramps Web UI, Celery worker, and private Valkey queue. Caddy proxies HTTP port 5000. The worker and queue have no published ports.

1. Run `./prepare-stack.sh` and set `GRAMPSWEB_BASE_URL` to the HTTPS hostname. Choose `GRAMPSWEB_TREE` once and keep it stable.
2. Put a random `GRAMPSWEB_SECRET_KEY` in the Gramps Web Infisical project's `prod:/` and stage with the [shared helper](../../scripts/stage-infisical-stack-env.py).
3. Run `docker compose --env-file stack.env --env-file /private/gramps-web/stack.env up -d`.
4. Protect the hostname with a Cloudflare Access allow policy or complete initial owner setup over a private path before publishing the tunnel route. Verify native login with an invited account before adding family records.

Back up the tree, local user database, media and signing key. Preserve mounted indexes and caches for quick recovery. Stop the app and worker together for a consistent filesystem snapshot. A restore should verify a login and read a tree, a source and attached media.

[Gramps Web deployment](https://www.grampsweb.org/install_setup/deployment/)
