# Feature Specification: Additional P2P services

**Feature Branch**: `codex/p2p-network-additions`
**Created**: 2026-11-07
**Status**: Authorized implementation
**Input**: Add Reticulum/LXMF, Radicle, Veilid and Hyphanet in Docker, following existing owner access, secrets and resource patterns. Enable optional web interfaces and provide read-only status pages for services without a GUI. Limit Radicle to maintained personal repositories, including private repositories only with effective restrictions.

## User Scenarios & Testing

### User Story 1 - Use additional networks (Priority: P1)
The owner can use four new persistent services and view their current status through protected hostnames.
**Independent Test**: Check each daemon and its real network/status interface, plus owner sign-in and anonymous denial.
**Acceptance Scenarios**:
1. Given a new service, when started, then identity and state survive replacement.
2. Given a visitor without owner credentials, when requesting a web panel, then existing owner authentication is required.
3. Given a headless service, when viewing its panel, then only allowlisted status data is returned and arbitrary management commands are refused.

### User Story 2 - Replicate personal repositories (Priority: P1)
The owner browses maintained personal Git repositories without publishing private data.
**Independent Test**: Inspect the exact selected GitHub owner, visibility, fork/archive flags and Radicle inventory; verify denied private network paths.
**Acceptance Scenarios**:
1. Given maintained personal public repositories, when imported, then only their explicit allowlist is seeded and unrelated repositories remain blocked.
2. Given private repositories and the current unresolved upstream protocol vulnerability, when selecting imports, then private repositories remain excluded and unchanged on GitHub.
3. Given a future fixed protocol, when private imports are proposed, then confidentiality, peer authentication, owner-only web access and explicit repository restrictions must pass before any private bytes are imported.

### User Story 3 - Operate with low background impact (Priority: P2)
The owner retains foreground responsiveness and recoverable service state.
**Independent Test**: Check relative CPU/I/O priority, bounded memory/logs, exact vault readback and verified Restic recovery before shared ingress changes.
**Acceptance Scenarios**:
1. Given a generated identity or runtime secret, when deployed, then its exact recovery value is in Infisical and startup uses restricted local state.
2. Given an ingress failure, when rolled back, then existing panels and routes remain available.

### Edge Cases
- No private repository is imported into this deployment while the upstream vulnerability remains unresolved.
- GitHub metadata must be rechecked before import; a repository made private must not be newly published.
- No original working checkout, local untracked data or organization repository is imported.
- An optional GUI may expose a privileged API; authentication must cover both.
- A headless API response may include keys; the status response must exclude them.
- Existing native i2pd and its BlackArch metapackage remain installed by explicit user choice.

## Requirements
### Functional Requirements
- **FR-001**: Deploy the four requested P2P services as independently maintained container contracts.
- **FR-002**: Enable native optional web interfaces and read-only status pages for Reticulum/LXMF and Veilid.
- **FR-003**: Preserve existing owner-group Cloudflare Access and Authentik owner MFA patterns.
- **FR-004**: Publish no host admin listeners outside loopback; private repository bytes must never enter this deployment until a verified upstream fix and effective access restrictions are available.
- **FR-005**: Import only maintained, personal, non-fork, non-archived repositories owned by the verified account; recheck visibility and owner before import.
- **FR-006**: Public Radicle uses default-block seeding and explicit selected public repositories. Private repository bytes never enter public storage.
- **FR-007**: Escrow all new credentials, identities and Docker environment secrets in Infisical with exact readback.
- **FR-008**: Use existing Restic recovery, verify covered paths and restore proof before changing shared ingress/authentication.
- **FR-009**: Preserve existing services and lower new nodes' relative CPU/I/O priority without hard bandwidth throttling.

### Key Entities
- Service: verified software/image, persistent identity/state, lifecycle and status.
- Repository allowlist: canonical owner/name, visibility, fork/archive flags and selected destination.
- Recovery receipt: exact source coverage, snapshot ID and restore evidence.

## Success Criteria
- **SC-001**: Four new services run and expose useful owner-protected panels.
- **SC-002**: Public Radicle inventory contains only the approved public set; private repositories remain on GitHub and are absent from Radicle storage.
- **SC-003**: Every generated secret has an exact verified vault record.
- **SC-004**: Existing panels and native routing/desktop services keep their prior behavior.
- **SC-005**: Replacement of each new container preserves its identity and application records.

## Assumptions and security decision
The authenticated GitHub owner is authoritative. The user approved public personal repositories and then requested maintained private repositories if restricted. The upstream Radicle FAQ and 2026-09-23 security disclosure warn that all current 1.x releases lack effective private transport confidentiality/authentication, including when a VPN merely hides traffic. The conditional request for private repositories is deferred: none will be imported while that protocol is vulnerable. An isolated disposable test verified local private initialization with the node stopped, but radicle-httpd 0.30.0 omits private repositories from its API. Upstream source also explicitly rejects private repository endpoints. A local-only store therefore does not provide the requested standard web functionality. Private repositories remain on GitHub until a verified fixed protocol and effective repository restrictions are available. No VPN or node allowlist is treated as a workaround.
