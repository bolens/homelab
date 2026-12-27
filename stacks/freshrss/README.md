# RSS reader (FreshRSS)

Self-hosted RSS feed aggregator: subscribe to feeds, categories, star articles, and use extensions. Feedly-like experience with no account limits.

**Website:** https://freshrss.org
**Docs:** https://freshrss.github.io/FreshRSS/
**GitHub:** https://github.com/FreshRSS/FreshRSS
**Docker image:** https://hub.docker.com/r/linuxserver/freshrss
**Releases:** https://github.com/FreshRSS/FreshRSS/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `PUID` / `PGID` if you want volume files owned by a specific user (e.g. `id your_user`); default `1000:1000` is fine for most setups.
   - Set `TZ` to your timezone if different from America/Denver.
2. **Deploy:** `docker compose up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **First run:** Open FreshRSS via Caddy (e.g. freshrss.home, freshrss.yourdomain.com), complete the web setup wizard (language, default user, SQLite is pre-configured).

The stack uses a **named volume** (`freshrss_config`) so it works when deployed from Arcane's Compose editor.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; use freshrss.home, freshrss.yourdomain.com, etc.) |
| **Network** | `ingress-public` (external), dedicated Caddy-to-service ingress |
| **Image** | LinuxServer FreshRSS (Alpine + nginx + PHP) |
| **Env** | `PUID`, `PGID`, `TZ` (all optional with defaults) |
| **Storage** | Named volume: `freshrss_config` (config, SQLite DB, extensions) |

## Features

- **Feeds & categories** – Add feeds by URL, organize in categories.
- **Starred / read state** – Mark articles read or starred.
- **Multi-user** – Create multiple users; each has their own feeds (optional).
- **Extensions** – Add extensions under the config volume (see [LinuxServer docs](https://docs.linuxserver.io/images/docker-freshrss)); restart the container to activate.
- **External DB** – The setup wizard can use an existing MySQL/MariaDB instead of built-in SQLite if you prefer.

## Caddy reverse proxy

Example Caddy vhost (e.g. in your Caddyfile):

```
rss.yourdomain.com {
  reverse_proxy freshrss:80
}
```

Ensure the RSS stack is on `ingress-public` so Caddy can reach `freshrss:80`.

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose and optionally set `PUID`, `PGID`, `TZ` in the project environment.

## Full article extraction

FreshRSS can [retrieve truncated articles](https://freshrss.github.io/FreshRSS/en/users/04_Subscriptions.html#retrieve-a-truncated-feed-from-within-freshrss) without another RSS service. In each feed's advanced settings, set **Article CSS selector on original website** to a tested selector for that publisher. Add removal selectors only when needed. The fetcher reads static HTML and does not execute JavaScript. Do not apply a blanket selector to every feed.

Compare one representative feed entry with its original page, test the selector, preserve the current settings, then enable extraction only for that feed. Existing full-content feeds need no change. A bounded **Reload articles** can refresh existing entries after saving, while normal updates apply the selector to new or changed entries. Check article content and read/star state. Keep publisher credentials in Infisical and stage them only through the supported per-feed settings when needed.

Before changing live subscription settings, back up the configuration and SQLite state consistently and verify an isolated restore. Preserve all existing subscriptions, entries and read state.
