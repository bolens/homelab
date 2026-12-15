# Collabora Online

Collabora CODE serves browser-based office editing for Nextcloud over WOPI. The Compose service exposes only HTTP port 9980 on `ingress-sensitive`. Caddy and Cloudflare Tunnel terminate HTTPS and proxy the editor's WebSockets.

1. Run `./prepare-stack.sh`. Set `COLLABORA_HOSTNAME` to the external Office hostname and `COLLABORA_WOPI_ORIGIN` to the exact Nextcloud origin with port 443.
2. Run `docker compose --env-file stack.env up -d`.
3. Install the Caddy snippet privately and route the external name through the existing tunnel. Keep WebSockets and the browser, discovery, capabilities and editing paths available. The admin console is disabled. Avoid a separate interactive Access prompt on these protocol paths.
4. In Nextcloud Office, select **Use your own server** and enter the Collabora HTTPS origin. Limit Nextcloud's WOPI request allow list to the expected Collabora source. Exercise document creation, editing and saving on a test document.

Nextcloud supplies short-lived WOPI tokens and owns per-user document storage. Collabora reads and saves files through Nextcloud, using temporary working copies during editing. The Collabora stack needs no mount of the Nextcloud data root and has no static environment secret or persistent application volume. Back up the Nextcloud configuration and data before changing a live integration. Caddy probes `/hosting/discovery` because the upstream container lacks an HTTP client. Verify the response contains WOPI discovery XML and the external editor URL.

[Nextcloud Office integration guide](https://docs.nextcloud.com/server/stable/admin_manual/office/example-docker.html)
