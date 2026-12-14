# Private SyncClipboard service

## Acceptance
- A pinned Docker Compose service authenticates every clipboard API request.
- The portable default uses sensitive Caddy ingress without host ports.
- An explicit private TLS override can bind a selected local VM interface.
- Preparation is idempotent and never deploys. Secrets are staged from Infisical into an ignored mode-0600 cache.
- Public examples contain no private hostnames, paths, addresses, credentials, or keys.
- Host, NixOS Wayland, Windows, and macOS clients use validated TLS and synchronize test text, images and files.
- Existing clipboard paths remain available until replacement verification, then overlapping automatic synchronization is disabled.

Scope includes a new service with no existing application-data baseline. Existing Caddy, network, and unrelated service state must be preserved.
