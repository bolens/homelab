#! SMTP relay

Central **SMTP relay ("null client")** for your Docker stacks, based on [`boky/postfix`](https://github.com/bokysan/docker-postfix).
Apps send mail to this container; it then relays via your real mail provider (SES, Mailgun, SMTP relay from your ISP, etc.).

**Website:** https://github.com/bokysan/docker-postfix
**Docs:** https://github.com/bokysan/docker-postfix#readme
**GitHub:** https://github.com/bokysan/docker-postfix
**Docker image:** https://hub.docker.com/r/boky/postfix
**Releases:** https://github.com/bokysan/docker-postfix/releases

> This relay is for **outgoing mail from apps only**. It is not a full mailserver for end‑user inboxes.

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set at least:
     - `ALLOWED_SENDER_DOMAINS` (e.g. `yourdomain.com`).
     - `RELAYHOST` (e.g. `smtp.sendgrid.net:587` or `email-smtp.us-west-2.amazonaws.com:587`).
     - Optionally `RELAYHOST_USERNAME` / `RELAYHOST_PASSWORD` if your provider requires auth.
2. **Deploy:** `docker compose up -d` (from this directory), or deploy it as an Arcane project and set the same vars in the project **environment**.
3. **Use from apps:**
   - Inside Docker (same `mail-clients` network): `smtp-relay:587`.
   - From outside / other hosts: `smtp.yourdomain.com:587` (see **Public access** below).

The stack uses the dedicated `mail-clients` network so explicitly attached applications can reach the relay by container name. For one-time setup and how other stacks use this relay, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).

## Secret delivery and recovery

A secrets manager can own `RELAYHOST_USERNAME` and `RELAYHOST_PASSWORD`. Import
existing provider credentials without rotating them during adoption. Deliver only
these keys to a mode-0600 local cache outside Git, inside a mode-0700 directory,
and supply it through the recorded Compose wrapper. After verifying the complete
effective model, remove migrated assignments from `stack.env` and any separate
`.env` mirror. Preserve sender restrictions, relay destination, TLS settings,
network access, and DKIM keys. A plain Compose invocation cannot supply removed
credentials; the verified cache permits startup during a secrets-manager outage.

When retaining an OpenDKIM deployment on this image, set `DKIM_BACKEND=opendkim`
explicitly before upgrading. Verify that the original signing keys and milter
settings survive the update.

Before an image update, record the active image and all persistent mounts,
quiesce the relay, and back up its configuration, queue, and signing keys. Restore
copies in isolation with no outbound access, check queue readability and key
integrity, and rehearse the candidate there. Preserve existing anonymous volumes
explicitly when adapting deployment inputs; never discard a queue to update an
image. Compare the queue and signing keys afterward, verify native configuration
and SMTP behavior, and retain the original compatible image for rollback. Do not
send test mail to external recipients as an update check.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Internal only by default (no host port). Mail clients use `smtp-relay:587` on `mail-clients`. |
| **Network** | `mail-clients` (external), limited to the relay and configured mail clients. |
| **Image** | `boky/postfix:v5.2.1` |
| **Env** | `ALLOWED_SENDER_DOMAINS` (recommended), `RELAYHOST` (required), optional `RELAYHOST_USERNAME`, `RELAYHOST_PASSWORD`, `POSTFIX_myhostname`, `POSTFIX_message_size_limit`, `TZ`. See `stack.env.example` and upstream docs. |

### Example: Password Pusher

In `stacks/password-pusher/stack.env` (or the Arcane project environment), point Password Pusher at the relay:

- For apps on the same Docker host (recommended):
  - `PWP__MAIL__SMTP_ADDRESS=smtp-relay`
  - `PWP__MAIL__SMTP_PORT=587`
  - `PWP__MAIL__SMTP_STARTTLS=true` (or `false` if you relay over plain TCP inside Docker and let the relay do TLS to the provider)

- From outside Docker (or if you want a single hostname everywhere):
  - `PWP__MAIL__SMTP_ADDRESS=smtp.yourdomain.com`
  - `PWP__MAIL__SMTP_PORT=587`

### Example: Infisical

In `stacks/infisical/stack.env` (or Arcane's project environment):

- `SMTP_HOST=smtp-relay` (or `smtp.yourdomain.com` if you prefer the public hostname)
- `SMTP_PORT=587`
- `SMTP_FROM_ADDRESS=noreply@yourdomain.com`
- `SMTP_FROM_NAME=Infisical`

## Internal-only mailing (Mailpit)

For development or homelab use where you **do not want mail to leave your network**, use [Mailpit](https://mailpit.axllent.org) as the relay target:

1. Deploy the **mailpit** stack (`stacks/mailpit`).
2. In `stack.env`, set `RELAYHOST=mailpit:1025` (leave `RELAYHOST_USERNAME` and `RELAYHOST_PASSWORD` empty).
3. Restart the postfix stack.

Apps still send to `smtp-relay:587`; Postfix relays to Mailpit, which catches all mail and displays it in a web UI at `https://mailpit.yourdomain.com`. No mail is delivered externally.

## Choosing a relay provider (2026)

| Provider | Free tier | After free tier | RELAYHOST |
|----------|-----------|-----------------|-----------|
| **Brevo** | 300 emails/day (~9,000/mo) | From ~$9–15/mo | `smtp-relay.brevo.com:587` |
| **Resend** | 3,000 emails/mo (100/day) | ~$20/mo for 50k | `smtp.resend.com:587` |
| **AWS SES** | 3,000/mo for first 12 months | **$0.10 per 1,000** | `email-smtp.REGION.amazonaws.com:587` |
| **Mailgun** | 100 emails/day | From $15/mo (10k) | `smtp.mailgun.org:587` (US) or `smtp.eu.mailgun.org:587` (EU) |
| **SendGrid** | 100/day for 60-day trial | From ~$20/mo | `smtp.sendgrid.net:587` |

**Homelab recommendation:** **Brevo** has the most generous free tier (300/day, no credit card). **AWS SES** is cheapest at scale ($0.10 per 1,000). Verify current pricing on each provider's site before signing up.

## Public access (`smtp.yourdomain.com`)

The relay itself is **not HTTP**; Caddy cannot proxy SMTP the same way it proxies web apps. Recommended approach:

- **Cloudflare Tunnel:** add a **Public Hostname** `smtp.yourdomain.com` with service `tcp://smtp-relay:587` (or `tcp://localhost:587` if you map the port on the host).
- **Direct port forward:** map port `587` on your router to the Docker host and map `587` on the host to the container if needed.

This stack does **not** publish any host ports by default so that Caddy / Cloudflare Tunnel (or your router) can control exposure.

When you hit `https://smtp.yourdomain.com` in a browser, Caddy will just return a simple message; SMTP clients must use port `587`.

## Caddy / DNS

- **DNS:** create `smtp.yourdomain.com` in Cloudflare pointing at your tunnel or host as you do for other services.
- **Caddy:** the `Caddyfile` defines `smtp.yourdomain.com` so:
  - HTTP (`:80`) host routing still works from the tunnel.
  - HTTPS certificates are issued via Cloudflare DNS for `smtp.yourdomain.com`.

There is no HTTP reverse proxy for the relay itself; apps talk SMTP directly to port `587`.
