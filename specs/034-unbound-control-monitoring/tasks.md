# Tasks: Unbound control and monitoring

Existing prototype work predates this task list. No retrospective completion is implied.

- [x] T001 Complete per-instance stopped-state restore verification and rolling deployment. Verify DNSSEC, trust anchors and authenticated control. Record failures and recovery in private receipts.
- [x] T002 Adopt private local restart caches and maintenance guards for both DNS pairs. Verify unchanged AdGuard users and no live Infisical dependency at restart.
- [x] T003 Add and validate the portable dashboard, monitoring override, staging helper, environment and documentation contracts.
- [x] T004 Add both scrape targets to the existing monitoring configuration. Verify healthy targets, dashboard series and preservation of Grafana records.
- [x] T005 Verify private-only metrics publishing and no published control port. Run focused validators and `make validate`.
- [x] T006 Remove only operation-created backup/restore copies after successful acceptance. Retain receipts and report any remaining verification gaps.


## Acceptance evidence

Live receipts retained privately record isolated restore verification, rolling
secondary/primary acceptance, preserved static resolver files and public DNSKEY
records, unchanged AdGuard authentication and containers, certificate-positive
and certificate-negative control tests, private-interface publishing, restart
cache guards, two healthy scrape targets and both resolver series for all ten
Grafana panels. Existing Grafana unified resources, users and data sources match
the consistent database backup. Only operation-created temporary backups,
restore copies, fixtures and credential exports were removed after acceptance.

Source checks: two AdGuard tests and three Unbound certificate tests passed.
The optional monitoring Compose rendered with synthetic inputs and refused a
missing private bind address. Generated documents and Pages were refreshed.
`make validate` and the focused whitespace check passed. No commit, push or
registry publication was performed.
