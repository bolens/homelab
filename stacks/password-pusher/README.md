# Password Pusher

Secure password and secret sharing: create shareable links with **view limits** and **expiration**. Recipients see the secret once (or a set number of times), then the link expires. Optional passphrase for extra protection.

**Website:** https://pwpush.com
**Docs:** https://docs.pwpush.com
**GitHub:** https://github.com/pglombardo/PasswordPusher
**Docker image:** https://hub.docker.com/r/pglombardo/pwpush
**Releases:** https://github.com/pglombardo/PasswordPusher/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `PWPUSH_MASTER_KEY` (required). Generate with the command below, or at https://us.pwpush.com/generate_key.
2. **Deploy:** `docker compose up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **Access:** Open via Caddy (e.g. https://pwpush.home or https://pwpush.yourdomain.com). Create a push, set "Expire after X views" and/or "Expire after X days", share the link.

## Generating keys and secrets

**PWPUSH_MASTER_KEY** (required) – used to encrypt pushes. Generate a random key:

```bash
openssl rand -base64 32
```

Set the output as `PWPUSH_MASTER_KEY` in `stack.env`. Alternatively, generate a key at https://us.pwpush.com/generate_key.

The stack uses a **named volume** for the SQLite database and file uploads, so it works when deployed from Arcane.

## Infisical delivery

Use a dedicated Infisical project with the existing `PWPUSH_MASTER_KEY` and,
when configured, `SECRET_KEY_BASE` in `prod:/`. The master key decrypts stored
pushes and the session key signs cookies. Preserve both values during adoption.

Stage those assignments from Infisical into `secrets/infisical.env`. Use a
mode-`0700` directory and a mode-`0600` file containing one literal
`KEY=value` assignment per line. The override requires Docker Compose 2.30
or later and reads the file in raw mode, so omit quotes and escaping.
Verify exact read-back and the resolved service environment privately before
removing the assignments from `stack.env` or its mirrors.

```bash
docker compose --env-file stack.env -f docker-compose.yml \
  -f docker-compose.infisical.yml up -d
```

For the CLI's default file discovery, link `docker-compose.override.yml` to
`docker-compose.infisical.yml` if no local override exists. If you already
have a local override, add the required env-file binding there and preserve
its other settings. Include the active override in explicit `-f` invocations.
Preparation copies the settings template. Stage credentials before deployment.
Use the accepted private cache for offline recreation and refresh it using the
[Infisical delivery workflow](../../documents/INFISICAL-DELIVERY.md).

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `pwpush:5100`) |
| **Network** | `ingress-sensitive` (external), dedicated Caddy-to-service ingress |
| **Image** | `pglombardo/pwpush:stable` |
| **Env** | `PWPUSH_MASTER_KEY` (required); optional `TZ`, `PWP__HOST_DOMAIN`, `PWP__HOST_PROTOCOL`, `PWP__ENABLE_LOGINS`, `PWP__PURGE_AFTER` |
| **Storage** | Named volume `pwpush-storage` (SQLite + file pushes) |

## Features

- **View limits**, Expire after 1 view, 2 views, etc.
- **Expiration**, Expire after X days or hours.
- **Optional passphrase**, Require a password to reveal the secret.
- **Text, files, URLs, QR**, Multiple push types (can disable in config).
- **Optional logins**, User accounts (requires SMTP for confirmation emails and password resets; see below).

**Confirmation emails:** If you signed up but never got a confirmation email, SMTP is not configured. Either [configure SMTP](#smtp-optional) below, or confirm your account manually: `docker exec -it pwpush bin/pwpush console`, then run `user = User.find_by(email: 'your@email.com'); user.confirm` and `exit`.

Defaults for new pushes (e.g. default days, max views) are configurable via [environment variables](https://docs.pwpush.com/docs/self-hosted-configuration/).

## SMTP (optional)

To send signup confirmation emails and password-reset emails, set these in your `stack.env` or the Arcane project environment (see [docs](https://docs.pwpush.com)):

- `PWP__MAIL__SMTP_ADDRESS`, `PWP__MAIL__SMTP_PORT`, `PWP__MAIL__SMTP_USER_NAME`, `PWP__MAIL__SMTP_PASSWORD`
- `PWP__MAIL__SMTP_AUTHENTICATION=plain`, `PWP__MAIL__SMTP_STARTTLS=true`
- `PWP__MAIL__MAILER_SENDER` (e.g. `"Password Pusher" <noreply@yourdomain.com>`)
- `PWP__HOST_DOMAIN` and `PWP__HOST_PROTOCOL=https` so links in emails point to your instance

Without SMTP, you can still confirm users manually via the app console (see note above).

For the shared **Postfix** relay and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md) and [stacks/postfix/README.md](../postfix/README.md).

**Example (using the `smtp-relay` stack):**

- Inside Docker on the same host / `mail-clients` network:
  - `PWP__MAIL__SMTP_ADDRESS=smtp-relay`
  - `PWP__MAIL__SMTP_PORT=587`
  - `PWP__MAIL__SMTP_STARTTLS=true` (or `false` if relay uses plain TCP, e.g. internal-only Mailpit)
  - Leave `PWP__MAIL__SMTP_USER_NAME` and `PWP__MAIL__SMTP_PASSWORD` empty when using the relay without auth
- From outside Docker (or if you prefer a single hostname everywhere):
  - `PWP__MAIL__SMTP_ADDRESS=smtp.yourdomain.com`
  - `PWP__MAIL__SMTP_PORT=587`

**Internal-only (Mailpit):** If Postfix relays to Mailpit (`RELAYHOST=mailpit:1025`), all emails are caught locally. View them at `https://mailpit.yourdomain.com`.

## Caddy reverse proxy

Example Caddy vhost (e.g. in your Caddyfile):

```
pwpush.home, pwpush.yourdomain.com {
  reverse_proxy pwpush:5100
}
```

Ensure the stack is on `ingress-sensitive` so Caddy can reach `pwpush:5100`.

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose and set `PWPUSH_MASTER_KEY` (and optional vars) in the project environment.
