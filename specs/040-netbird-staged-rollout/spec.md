# Feature Specification: Staged NetBird application rollout

**Created**: 2026-11-06

**Status**: In progress

**Input**: Roll out remaining stacks in stages under the split DNS guide while
keeping existing Cloudflare Tunnels working.

## User Scenarios & Testing

### User Story 1 - Preserve public access while adding private access (P1)

For each eligible application, intended clients can use its existing hostname
through the VPN while public DNS, tunnel behavior and authentication stay intact.

Acceptance: record public A/AAAA and application/Access behavior before and after
one bounded wave; verify private DNS, routing, TLS and protected API behavior.

### User Story 2 - Promote assessed cohorts (P1)

The coordinator first pilots a small wave on a restricted peer, then tests a
representative mobile client before promoting the approved application group.
A failed authentication, forwarding or public-path gate stops promotion.

Acceptance: retain per-host records, previous values and explicit cohort IDs.
No unassessed stack or client gains distribution through a parent-wide zone.

### User Story 3 - Continue across agents (P2)

A subsequent agent can identify completed waves, pending gates and held stacks
without reusing stale assumptions or overlapping shared writers.

Acceptance: maintain the private inventory, wave ledger, sanitized evidence and
rollback plan under the documented ownership handoff.

## Requirements

- Preserve public DNS/Tunnel/Access, peer identities, image pins and unrelated policies.
- Assess application authentication on the actual private path before distribution.
- Keep control-plane and identity bootstrap names outside ordinary app waves.
- Use narrow existing gateway resources and dedicated pilot distribution groups.
- Verify A/AAAA, VPN forwarding, TLS, authenticated access and expected denial.
- Record platform-specific evidence separately from container-only proof.
- Verify Restic recovery before mutation and final service/preservation state after it.
- Hold unsafe or unavailable stacks with an explicit reason instead of bypassing a gate.
- Keep secret values and private rollout records outside Git.

## Success Criteria

The expanded assessed wave passes its documented pilot and platform gates before
promotion. Public-path checks remain equivalent to their baseline. Every remaining
inventory candidate has a recorded next stage or assessment status. Rollback can
restore only the wave-owned distribution without changing public tunnels.

## Assumptions

Existing ingress, secret delivery and monitoring remain their current owners.
The rollout expands through successively larger authorized waves. Native
authentication qualifies the first cohorts. Applications that depend on public
Access require a verified private authentication gateway before distribution.
Remaining candidates stay held until their own gates pass. Human client tests occur outside backup or failover outages.
