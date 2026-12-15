#! Mailpit

Local **SMTP catcher** for development and testing. Receives all mail on port 1025 and displays it in a web UI (port 8025). No external delivery, ideal for internal-only mailing when combined with the Postfix relay.

**Website:** https://mailpit.axllent.org
**Docs:** https://mailpit.axllent.org/docs/
**GitHub:** https://github.com/axllent/mailpit
**Docker image:** https://hub.docker.com/r/axllent/mailpit

## Quick start

1. **Deploy:** `docker compose up -d` (from this directory).
2. **Use with Postfix:** In `stacks/postfix/stack.env`, set `RELAYHOST=mailpit:1025` for internal-only mode. Restart the postfix stack.
3. **View mail:** Open `https://mailpit.yourdomain.com` (via Caddy; replace with your hostname).

Mailpit and Postfix share `mail-clients`. Mailpit also joins `ingress-admin` for its web UI. Apps send to `smtp-relay:587`; Postfix relays to Mailpit; Mailpit catches everything.

## Configuration

| Item | Details |
|------|---------|
| **SMTP** | Port 1025 (no auth, no TLS) |
| **Web UI** | Port 8025 (behind Caddy at `mailpit.yourdomain.com`) |
| **Network** | `mail-clients` for SMTP; `ingress-admin` for the web UI |
| **Image** | `axllent/mailpit:latest` |

No host ports by default; access via Caddy for the web UI and via Docker network for SMTP.

## Persistence and existing installations

Compose stores messages, attachments and database state in `mailpit_data` at
`/data/mailpit.db`. Keep this path with the mounted volume. The image's default
temporary database does not survive recreation.

Before migrating a running temporary database, quiesce Mailpit and capture its
SQLite file together with WAL and SHM companions. Back up that state and the
current configuration through the existing Restic repository. Restore into
isolated storage, check SQLite integrity and message counts, then populate a new
empty volume with matching ownership before recreating the same image. Verify
existing messages and application readiness before removing staging. Do not
recreate first or overwrite a nonempty volume.

For subsequent updates, back up and restore-check the complete data volume and
private configuration. Preserve the previous compatible image and recovery
point. Keep [Arcane-managed live sources](../arcane/README.md#optional-native-automations)
separate from repository image pins when opting into automatic updates.

## Dependencies

- **Postfix:** For internal-only mode, deploy both Mailpit and Postfix. Set Postfix `RELAYHOST=mailpit:1025`. See [stacks/postfix/README.md](../postfix/README.md#internal-only-mailing-mailpit).
