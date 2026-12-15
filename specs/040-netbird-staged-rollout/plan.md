# Plan: Staged NetBird application rollout

Follow documents/NETBIRD-SPLIT-DNS-ROLLOUT.md. This chat coordinates shared writers.
Inventory live ingress and current distributed zones with a read-only Auditor.
Keep private hostnames, IDs, configuration baselines and evidence in a private
wave ledger. Other chats have released overlapping NetBird/Caddy/group ownership.

Assess the full remaining ingress inventory and select a larger eligible wave.
The current wave contains ten applications with existing-credential authentication
proof. Keep protected-only, SSO-pending and unavailable candidates in the backlog.
Read each source contract and test private authentication with its existing
protected native credential. Do not change application data or public records.

Verify the current Restic recovery baseline before a pilot-group/zone mutation.
Use the legitimately signed-in administrator dashboard for staged changes if no
bounded authenticated API session is available. Do not create a standing elevated
API credential. First distribute to the restricted monitoring peer, verify private
DNS/routing and both authenticated/anonymous API outcomes, then assess one mobile
peer before promotion to the existing application client group.

Rollback restores zone distribution/enabled state and removes only operation-owned
pilot membership. Preserve all existing groups, resource ports and identities.
Do not broaden routes or remove authentication to make an application pass.
Retain an assessed/held/unassessed inventory and a documented next wave.

The next authorized wave targets more than fourteen additional applications.
For applications that currently depend on public Access, prepare a bounded
owner-only Authentik forward-auth guard on private HTTPS. Preserve public HTTP
tunnel routes and internal backend traffic. Back up and restore-verify Authentik
and complete gateway configuration before changing either. Verify missing or
spoofed identity headers cannot bypass the guard. Pilot legitimate owner SSO
and application use before promotion. Record exact created objects, previous
configuration and rollback scope. Do not grant new users or broaden routes.
