# BookOrbit deployment

Run BookOrbit on the media host with persistent application data and PostgreSQL. Index
existing audiobooks, ebooks and PDFs, comics, and manga in place.

- Each library is visible in BookOrbit, including libraries awaiting content.
- BookOrbit can read the shared files and cannot modify them through its mounts.
- Infisical holds the deployment secrets and the administrator credential.
- The requested HTTPS hostname reaches BookOrbit through Cloudflare Tunnel
  and Caddy. Library APIs require BookOrbit authentication.
