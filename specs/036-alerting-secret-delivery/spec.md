# Alertmanager credential delivery and alerting image updates

Status: verified; authorized live maintenance completed 2026-11-06.

The operator needs Alertmanager and Blackbox Exporter updated without changing alert routing, notification history, silences, probe policy, or service exposure. Alertmanager must consume the existing producer-owned Gotify bearer token from a private dedicated file. Infisical remains the canonical source; do not rotate or duplicate the producer credential. Blackbox has no identified application credential.

Acceptance:
- Verify isolated restores of all affected configuration and persistent Alertmanager state before updating.
- Run old and new native readers against recovered state. Compare offline routing and silence records without sending artificial notifications.
- Verify the canonical Gotify key equals producer and consumer values; stage a private dedicated file with an offline fingerprint check. Remove the obsolete template-directory token only after successful adoption.
- Preserve unrelated configuration, resource limits, networks, ports and Blackbox NET_RAW/egress. Preserve module definitions and compare representative real probe outcomes, including probe_success.
- Preserve Alertmanager's new restrictive CORS default; same-origin API access must work.
- Finish focused checks and repository validation, record evidence, then remove only operation-created temporary backups, fixtures and credential exports.


Evidence: quiesced archives extracted and matched full content and metadata;
old/new native recovery retained all 11 notification records and zero silences;
six offline routing cases matched without synthetic notifications. The existing
producer Infisical key matched both endpoints and was not rotated or duplicated.
Dedicated private file and offline fingerprint guard passed; obsolete template
copy removed. Both services healthy with original runtime controls. Controlled
HTTP/TCP positive/negative, DNS and ICMP tests passed; seven fixed live probe
module+target pairs all passed. One transient DNS result passed on repeated old
and new readers; comparisons use fixed targets because scrape list order varies.
Public native example, three helper tests, shell syntax, whitespace checks and
make validate passed. Validation retained the existing generated PostHog skip
and two existing preparation/example warnings. Operation-created backups,
restore copies, credential exports and fixtures removed after acceptance.
Private secret-free receipts remain under the operation's homelab-private state.
