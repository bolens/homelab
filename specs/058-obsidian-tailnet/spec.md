# Private HTTPS for large Obsidian uploads

- An enrolled remote device can send a WebDAV upload larger than the public proxy limit to the same Grove vault.
- The private route requires a NetBird connection by default or Tailscale as fallback, a trusted HTTPS certificate, and the existing WebDAV login.
- Public WebDAV retains its current Cloudflare Tunnel route and authentication.
- Existing vault files and desktop synchronization continue to use their current storage.
