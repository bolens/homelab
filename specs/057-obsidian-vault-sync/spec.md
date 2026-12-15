# Obsidian vault sync

- Serve the existing vaults in the operator-selected storage directory through authenticated WebDAV.
- Give remote clients a TLS endpoint through Caddy and Cloudflare Tunnel with no published Docker ports.
- Keep the WebDAV login in Infisical and give the server a bcrypt password hash.
- Keep hidden Obsidian settings and plugin credentials out of remote file transfers.
- Verify the existing vault files by hash after setup and prove bidirectional sync from a local Obsidian client directory.
