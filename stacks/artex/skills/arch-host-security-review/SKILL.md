---
name: arch-host-security-review
description: "Review an owned Arch Linux host from scoped inspection evidence, covering running updates, SSH, sudo, Polkit, services and sensitive permissions."
---
# Arch host security review

Establish the authorized host and evidence provenance. Use scoped host inspection exports or an explicitly authorized runner. Record host, capture time and execution context. The ARTEX container's package database, account files and services describe that container. Its view of a shared kernel provides only part of the host evidence.

Compare the running kernel with installed kernel packages and boot configuration. Inventory relevant packages and match security advisories with version and backport evidence. Distinguish an installed update from a booted kernel or restarted process. Avoid partial package upgrades during remediation.

Review effective SSH settings and authentication paths, sudo rules and Polkit policies, listening services and their owning units. Trace socket activation and unit overrides where relevant. Inspect writable privileged executable, service and configuration paths using selected metadata. Identify the account that can write a privileged input and the process that consumes it before reporting escalation risk.

Collect selected configuration fields and permissions with private values redacted. Preserve the user's recovery transport. This review begins with observations and does not require changing firewall rules, authentication or boot state. Apply remediations only within their own authorized task scope.

Report affected boundary, effective source, evidence freshness, privilege prerequisites and a concrete acceptance check. Mark container-only or missing host evidence as a gap. Retest intended login and service behavior alongside the corrected boundary.

[Arch Linux security guidance](https://wiki.archlinux.org/title/Security)
