# Six-stack homelab expansion

Add Collabora Online for Nextcloud Office, Frigate for local camera recording, Recyclarr for previewable Sonarr and Radarr profile management, Gramps Web for family history, Speedtest Tracker for WAN measurements, and scanservjs for browser-based scanning.

- Each stack can be prepared repeatedly without changing existing configuration or starting services.
- Infisical holds managed production credentials. Deployment can restart using an owner-only local cache.
- Caddy serves browser endpoints. Cloudflare Tunnel publishes eligible endpoints after their access controls are verified. Recyclarr has no public endpoint.
- Camera and scanner integrations require explicit device details. Recyclarr can preview changes before applying them.
