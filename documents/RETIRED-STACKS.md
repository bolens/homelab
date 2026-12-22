# Retired stacks

These stacks were removed from the catalog after their replacements were in
service. Start new installations with the replacement. If you still run a
retired stack, follow the replacement's migration guidance before you stop it,
and keep its volumes until the replacement has been verified.

| Retired stack | Replacement | Why it was retired |
| --- | --- | --- |
| `headscale` | [NetBird](../stacks/netbird/README.md) | NetBird provides the private mesh, its own identity integration and peer monitoring. |
| `tailscale-exporter` | [NetBird](../stacks/netbird/README.md) | It only reported on a Tailscale tailnet. NetBird peer health is covered by that stack's own monitoring. |
| `ntfy` | [Gotify](../stacks/gotify/README.md#notification-migration) | Notification producers moved to Gotify. ntfy users, tokens and subscriptions do not transfer. |
| `promtail` | [Grafana Alloy](../stacks/grafana-alloy/README.md#host-files-and-journal-migration) | Promtail reached end of life on March 2, 2026. Alloy collects Docker logs, host files and journald. |
| `watchtower` | [Diun](../stacks/diun/README.md) | Unattended image updates skipped the backup-first update workflow. Diun reports new images, and updates go through that workflow. |
| `pihole` | [AdGuard Home](../stacks/adguard-home/README.md) | AdGuard Home serves the network's DNS filtering, with Unbound upstream. |
| `wireguard` | [NetBird](../stacks/netbird/README.md) | NetBird provides WireGuard-based remote access with identity and per-peer policy. |
| `ddns-updater` | [NetBird](../stacks/netbird/README.md#dynamic-public-dns) | NetBird's DNS updater keeps the public record current. |
| `ombi` | [Seerr](../stacks/seerr/README.md) | Media requests go through Seerr. |
| `asking` | [asking-ng](../stacks/asking-ng/README.md) | asking-ng is the maintained successor. |
| `portainer` | [Arcane](../stacks/arcane/README.md) | Arcane manages Compose projects on both hosts through a local manager and outbound agents. This example lived at the top-level `portainer/` path. |
| `komodo` | [Arcane](../stacks/arcane/README.md) | Arcane manages both hosts. Komodo was onboarded in observe-only mode and never managed a stack, deployment or build. |
| `docker-gc` | Host cleanup timer, [Arcane](../stacks/arcane/README.md) | It was never scheduled. A host systemd timer prunes unused images and bounded build cache, and Arcane can prune on demand. |
| `rtorrent-flood` | [rTorrent](../stacks/rtorrent/README.md), [Flood](../stacks/flood/README.md), [ruTorrent](../stacks/rutorrent/README.md) | The daemon and each web UI are now separate stacks that share rTorrent's socket. |
| `vector` | [Grafana Alloy](../stacks/grafana-alloy/README.md) | Alloy collects Docker logs, host files and journald for Loki. Vector was an unused alternative. |
| `seafile` | [copyparty](../stacks/copyparty/README.md#migrating-from-seafile-or-oasis) | copyparty serves plain files with resumable uploads, WebDAV and share links, without a database. Seafile libraries must be downloaded before it is stopped. |
| `oasis` | [copyparty](../stacks/copyparty/README.md#migrating-from-seafile-or-oasis) | OASIS had no upstream release after January 2023. copyparty covers its browsing, previews, playlists and share links. |

## Recovering a retired example

Every stack above except `seafile` and `oasis` is still present at `main`
revision `b3e97e8c`. Those two are present at `294c27f8`. To read or restore
one, for example to plan a migration from an existing installation:

```bash
git show b3e97e8c:stacks/ntfy/README.md
git restore --source=b3e97e8c -- stacks/ntfy
```

Restored files are historical examples. Do not deploy them for new
installations.

## Removing Portainer's Caddy import

The Caddy stack no longer mounts `portainer/` into the proxy. An existing
private `Caddyfile` may still contain
`import /etc/caddy/import/portainer/caddy_snippet.conf`. Remove that import, and
validate the configuration, before you recreate Caddy from the updated Compose
file. Otherwise Caddy cannot load the missing snippet and does not start. Follow
the [Arcane retirement sequence](../stacks/arcane/README.md#retire-portainer-and-verify)
for the manager itself, and keep the old `portainer_data` volume until Arcane has
been verified.
