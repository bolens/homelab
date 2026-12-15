# Shlink SQLite persistence and secret delivery

## User scenarios and acceptance

Shlink retains its existing links, visits, tags and registered API keys when
its container is replaced. Before the first replacement, verify a recovery
snapshot, confirm that the recovered SQLite database is readable, and start
Shlink against the recovered data in isolation.

The existing credentials are available from a dedicated Infisical project.
The normal Compose deployment uses a restricted local cache that supports
offline recreation. A missing cache blocks managed recreation. Remove the old
environment assignments after the replacement proves identical credential
delivery.

## Requirements

- Preserve the existing image and unrelated service settings.
- Keep SQLite on a local Docker volume with a single writer.
- Preserve the existing legacy volume and application-facing credential values.
- Verify original records, native API behavior and HTTPS before accepting each
  live step.
- Preserve encrypted recovery snapshots and remove temporary exports and
  disposable restores after acceptance.
