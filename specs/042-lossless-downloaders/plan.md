# Implementation plan

Own stacks/mornye and stacks/navidrums contracts, topology acquisition membership and generated catalogs. Pin upstream image digests. Use existing ingress-public network and connector-only origin routes with per-host JWT audiences. Persistent configuration uses named volumes. Preparation requires existing storage and preserves runtime files. No new privileges, devices or host ports.

Before shared configuration writes, verify a Restic recovery point for Caddy configuration. New installations have no previous application data. Keep provider configuration separate from web health. Validate contract audits, generated outputs and make validate, then live health, storage writes, persistence and browser access.
