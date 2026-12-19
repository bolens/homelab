# Podcast (Audiobookshelf)

Self-hosted podcast (and audiobook) server: subscribe to podcasts, stream or download episodes, sync progress across web and mobile apps.

**Website:** https://www.audiobookshelf.org
**Docs:** https://www.audiobookshelf.org/faq/server
**GitHub:** https://github.com/advplyr/audiobookshelf
**Docker image:** https://github.com/advplyr/audiobookshelf/pkgs/container/audiobookshelf
**Releases:** https://github.com/advplyr/audiobookshelf/releases

## Quick start

1. **Environment**
   - Copy `stack.env.example` to `stack.env`.
   - Set `TZ` to your timezone if different from America/Denver.
   - Confirm `AUDIOBOOKSHELF_AUDIOBOOKS_PATH` (default `/mnt/unraid/media/audiobooks`).
2. **Deploy:** `docker compose up -d` (or deploy it as an Arcane project and set the same vars in the project environment).
3. **First run:** Open Audiobookshelf via Caddy (e.g. audiobookshelf.home, audiobookshelf.yourdomain.com), create the admin account, then add libraries (e.g. Podcasts pointing at `/podcasts`) and subscribe to feeds.

Application state and podcast downloads use local named volumes. The audiobook
library is a read-only bind mount so Bookshelf or another organizer remains the
only service that writes media files.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; use audiobookshelf.home, audiobookshelf.yourdomain.com, etc.) |
| **Network** | `ingress-public` (external), dedicated Caddy-to-service ingress |
| **Image** | ghcr.io/advplyr/audiobookshelf:latest |
| **Env** | `TZ`; `AUDIOBOOKSHELF_AUDIOBOOKS_PATH` defaults to `/mnt/unraid/media/audiobooks` |
| **Storage** | `abs_config` and `abs_metadata` stay local; `${AUDIOBOOKSHELF_AUDIOBOOKS_PATH}` → `/audiobooks` (read-only); `abs_podcasts` → `/podcasts` |

## Features

- **Podcasts** – Subscribe by URL or search (iTunes), stream or download, auto-new-episode downloads.
- **Audiobooks** – Add one audiobook library rooted at `/audiobooks`.
- **Progress sync** – Web and mobile apps (iOS/Android) sync position and play state.
- **Libraries** – In the UI, add a "Podcast" library with path `/podcasts`, and optionally an "Audiobook" library with path `/audiobooks`.

Audiobookshelf does not support `PUID` or `PGID`. The media bind is read-only,
while `/config` and `/metadata` remain local Docker volumes as required for
their SQLite data. If you choose to run the whole container with Compose's
`user:` setting, update the ownership of both named volumes first.

## Caddy reverse proxy

Example Caddy vhost (e.g. in your Caddyfile):

```
podcast.yourdomain.com {
  reverse_proxy audiobookshelf:80
}
```

Ensure the podcast stack is on `ingress-public` so Caddy can reach `audiobookshelf:80`.

## Start

From this directory: `docker compose up -d`.
Create an Arcane project → paste the compose and optionally set `TZ` in the project environment.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Librarr acquisition

[Librarr](../librarr/README.md) can organize audiobooks into
`/data/audiobooks/Librarr` in its media mount. If
`AUDIOBOOKSHELF_AUDIOBOOKS_PATH` points to the same host `audiobooks` directory,
those files appear at `/audiobooks/Librarr` here, with the existing read-only
mount unchanged. Use the existing audiobook library to avoid overlapping roots.
For automatic scan requests, select Librarr's reader-network override and set
`ABS_URL=http://audiobookshelf:80`, a private API token, and the exact audiobook
library ID. Verify a specific new file appears; container health alone does not
prove the shared storage and scan configuration.

## Optional Gotify failure notifications

Use a dedicated `audiobookshelf-failures` Gotify application and the restricted
[Gotify adapter](../gotify/README.md#audiobookshelf-adapter). Configure its private
capability URL as the Apprise API URL in Audiobookshelf's notification settings.
Preserve queue limits, other notifications and existing library IDs. No library,
download, backup schedule or public ingress change is required.

Create one enabled notification for each selected event:

| Event | Destination marker | Exact title | Body template |
| --- | --- | --- | --- |
| `onBackupFailed` | `abs://backup-failed` | `Audiobookshelf backup failed` | `The application backup failed. Review Audiobookshelf backup logs.` |
| `onRSSFeedDisabled` | `abs://rss-disabled` | `Audiobookshelf podcast downloads disabled` | `Automatic downloads for {{title}} were disabled after {{numFailed}} failed feed requests. Review the feed in Audiobookshelf.` |

Leave the library unset for backup failures. For the feed event, select only
existing podcast libraries. If no podcast library exists, defer that notification
until one is deliberately configured. Keep successful backups, downloaded episodes
and individual RSS failures off. Restic alerts remain with the existing backup monitor.
Do not forward raw backup errors or feed URLs, which can contain private values.

Before changing live settings, record the image and database/library baseline.
Back up the complete config with SQLite's online backup method, restore privately
and verify hashes and database integrity. Preserve metadata and media unchanged.
Create each notification disabled with its exact title prefixed by `TEST:` and a space,
then use its native test action. Confirm one Gotify receipt, remove the test prefix
and enable it. The adapter accepts that test prefix without creating a real failure.
Verify original user, library and item records and service health after setup.
