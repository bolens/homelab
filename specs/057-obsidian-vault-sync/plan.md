# Implementation plan

Use Apache mod_dav for filesystem writes and a dedicated Caddy origin on the existing tunnel network. Give Apache a private network and mount the existing vault directory as its WebDAV document root. Run Apache as the vault owner. Require application authentication and keep dotfile contents private.

Keep the Compose, environment, preparation, origin, and operator contracts under `stacks/obsidian-sync`. Run a disposable DAV fixture first to check authentication, writes, moves, and interrupted uploads. Confirm the deployed HTTPS route and compare the source vault hashes after client initialization.
