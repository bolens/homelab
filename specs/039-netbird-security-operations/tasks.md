# Tasks: NetBird security operations

- [x] T001 Capture baseline, backup evidence and ownership release.
- [x] T002 Implement and verify categorized event/approval/credential metrics and alerts.
- [x] T003 Deploy a restricted persistent VPN-path probe and prove allow/deny behavior.
- [x] T004 Apply administrative OS posture and verify existing access.
- [x] T005 Prepare MFA enrollment and report the human enrollment boundary.
- [x] T006 Verify credential replacement and safe renewal/inventory behavior.
- [x] T007 Extend backup coverage and verify independent recovery and isolated restore.
- [x] T008 Update owning operations documentation, clean disposable secrets and validate.

Evidence: [validation.md](validation.md). T006 provides verified operator-driven
rotation and expiry monitoring; deployed Auditor permissions prohibit unattended
self-renewal, and no permanent elevated renewal credential was introduced.
The separate local recovery owner's personal MFA enrollment remains deferred.
