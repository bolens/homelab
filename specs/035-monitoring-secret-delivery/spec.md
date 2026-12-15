# Monitoring secret delivery and updates

Created: 2026-11-06. Status: verified.

The operator can update Grafana and Prometheus, preserving dashboards, accounts,
data sources, encryption, scrape configuration and stored metrics. Grafana's
existing encryption key moves to Infisical without rotation. Prometheus retains
credential ownership in the producing service's Infisical project, with private
file delivery and restart independence. Do not create duplicate canonical secrets.

## Acceptance

- Verify stopped-state backups through isolated restores before deployment.
- Rehearse new images against disposable recovered data with no production network access.
- Preserve Grafana user credentials, data sources and all dashboard resource specifications.
- Preserve historical Prometheus query results at a fixed baseline timestamp, retained blocks and scrape configuration.
- Verify existing credential bytes against Infisical and local consumers.
- Confirm both services are healthy, new samples arrive and dashboard queries work.
- Guarded restart uses private local files and does not need Infisical online.
- Roll back image/configuration/state if acceptance fails. Delete only this operation's temporary copies after success.
