# Plan

Own changes in stacks/grafana and stacks/prometheus. Preserve unrelated dirty
changes. Read the current Compose, environment, preparation, metadata and ingress
contracts. Grafana supports its Docker __FILE mechanism for the existing encryption
key. Prometheus already consumes a producer-owned metrics token file. Preserve
its canonical identity and consumer path rather than inventing a second secret.

Capture complete live models, volumes, configuration and fixed-time metric query
baselines. Quiesce one service at a time, restore and compare full persistent
state, verify SQLite and TSDB readability, and restart the original image while
rehearsing new images on isolated working copies. Import unchanged secrets only
after Infisical's own consistent restore is verified. Adopt private caches,
update owning Compose images, roll out one service at a time and compare protected
application data. Preserve ingress, networks and mounts except the explicit
read-only Grafana key-file mount. Run focused checks and make validate.
