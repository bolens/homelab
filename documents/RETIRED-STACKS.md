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

## Recovering a retired example

The last revision of `main` that contains all four stacks is `b3e97e8c`. To read
or restore one, for example to plan a migration from an existing installation:

```bash
git show b3e97e8c:stacks/ntfy/README.md
git restore --source=b3e97e8c -- stacks/ntfy
```

Restored files are historical examples. Do not deploy them for new
installations.
