# Plan: Unbound control and monitoring

The owning source is `stacks/unbound`: resolver image, optional monitoring override,
control fragment, certificate staging helper and operating instructions. The
AdGuard cache helper preserves native users YAML. Grafana owns the dashboard JSON.
Prometheus owns the optional scrape-job example. Preparation must preserve existing
files and must not start services.

Use distinct certificate-authenticated control identities on loopback and an
exporter sharing each resolver network namespace. Mount only the client key and
certificates in the exporter. Publish metrics on a private interface and retain
all current DNS network memberships and upstream behavior. Use upstream exporter
v0.6.0 with a checksum-pinned source archive. Keep runtime keys, host paths and
configuration outside public examples.

Roll secondary before primary. Quiesce each resolver for a fresh configuration
and state backup, restore it separately, compare integrity, and check the other
DNS endpoint before rollout. Compare public DNSKEY records independently of
mutable tracking comments. Restore prior image/config/state if acceptance fails.
Back up Grafana consistently and verify an isolated SQLite restore before adding
a provisioned dashboard. Preserve existing Prometheus jobs and validate the
candidate configuration before reload.

Constitution checks: portable public examples with explicit private-interface
inputs, opt-in publishing, no public control socket, private cached credentials,
verified recovery and source-generated catalogs. Run focused helper/Compose and
monitoring checks, then `make validate`. Keep live proof distinct from source checks.
