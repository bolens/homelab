# Tasks

- [x] T001 Capture versions, effective credential sources, data and configuration baselines.
- [x] T002 Restore-test backups and rehearse both candidate images in isolation.
- [x] T003 Import the unchanged Grafana key and verify producer-owned Prometheus credentials.
- [x] T004 Update portable contracts and deploy both services using verified private files.
- [x] T005 Verify data preservation, historical metrics, new scrapes, dashboard queries and restart guards.
- [x] T006 Run repository validation, record evidence and remove operation-created temporary exports and restores.


## Evidence

Private receipts retain complete stopped-state restore verification, isolated
candidate rehearsals, unchanged Grafana encryption-key readback, two preserved
users, three data sources and all existing dashboard resource specifications.
Plugin files and all 76 immutable TSDB block files passed hash comparisons.
Historical fixed-time queries matched and new samples arrived after rollout.
The full owning Compose file sets preserve network memberships, publishing,
mounts, commands, accounts and runtime limits. Both private restart guards pass
without Infisical access. Prometheus retains the producer-owned Gitea credential
with private consumer permissions rather than a duplicate canonical secret.

Acceptance inspected all 253 target labels. Fast scheduled targets recovered.
The 127 targets still awaiting their first 15-minute scrape had no scrape error
and were within their configured first interval. Representative pending jobs
passed native HTTP and metrics-parser checks without schedule changes. One
CrowdSec target was already down before maintenance. Public Prometheus retains
its Cloudflare Access gate and its private HTTPS origin is ready. Grafana's HTTPS
health reports version 13.3.0 with database ok. All ten Unbound panel expressions
return both resolver series.

Three Grafana and two Prometheus helper tests passed. The optional Grafana Compose
renders with synthetic file delivery and refuses a missing input. Generated
catalogs/Pages and make validate passed. The existing generated upstream bundle
skip remains outside this change. Temporary operation backups, restore copies,
fixtures and credential exports were removed after acceptance. Installed caches
and existing backup policies remain. No commit, push or registry publication occurred.
