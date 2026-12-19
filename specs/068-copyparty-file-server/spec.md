# Feature specification: copyparty replaces Seafile and OASIS

**Feature branch**: `feat/copyparty`
**Created**: 2026-12-19
**Status**: Implemented and deployed; see [tasks](tasks.md) for verification
**Base revision**: `294c27f8`
**Input**: The owner asked whether copyparty should replace Seafile and other
file stacks, then asked to set up copyparty in place of OASIS and Seafile, retire
and remove both stacks, serve it at the owner's public file hostname with the
same host access as other stacks, deliver its secrets through Infisical, deploy
it as an Arcane project rather than with a raw Compose command, and create an
administrator whose generated credentials are stored in Infisical.

The owner confirmed that neither Seafile nor OASIS holds application data that
needs to be preserved.

## User scenarios and testing

### User story 1: Browse, upload and share files from a browser (P1)

The owner signs in to the file hostname, browses the shared directory, uploads
files of any size and creates a share link for a folder or file.

**Independent test**: Sign in over the public and private paths, upload a test
file, read it back, and open a share link without an account.

**Acceptance scenarios**:

1. Given no session, when a visitor opens the hostname or sends a WebDAV
   request, then copyparty shows no files and requires a login.
2. Given the administrator's username and password, when the owner signs in,
   then the owner can read, upload, move, delete and administer.
3. Given a wrong username with the right password, when a client signs in, then
   copyparty rejects it.
4. Given a large file, when the owner uploads it through the public hostname
   with the browser uploader, then the upload completes in chunks below
   Cloudflare's request-body limit.

### User story 2: Same host access as the other stacks (P1)

The file hostname follows the established pattern: a Cloudflare Tunnel route to
the primary Caddy for public clients, and a NetBird custom zone that resolves the
hostname to the private gateway for enrolled clients.

**Independent test**: Resolve the hostname through a public resolver and through
the NetBird resolver, and check that each path serves copyparty with a publicly
trusted certificate.

**Acceptance scenarios**:

1. Given a public resolver, when a client resolves the hostname, then it gets
   Cloudflare's proxied answer and the tunnel delivers the request to Caddy.
2. Given a NetBird client in the application distribution groups, when it
   resolves the hostname, then it gets the private gateway address and Caddy
   serves a DNS-01 certificate for the hostname.
3. Given either path, when a client sends a forged `X-Real-IP`, then Caddy
   replaces it with the observed client address before copyparty sees it.

### User story 3: Credentials live in Infisical (P1)

The administrator password is generated once, stored in a dedicated Infisical
project and delivered to the Arcane project through an owner-only cache.

**Independent test**: Read the secret back from Infisical, compare its
fingerprint with the cache, and check that no tracked or Arcane Compose file
and no container command contains it.

### User story 4: Retired stacks leave no live surface (P2)

Seafile and OASIS no longer appear in the catalog, examples, generated
documentation, Caddy, the tunnel, public DNS or NetBird DNS, and their
containers and volumes are removed with the owner's approval.

## Requirements

- **FR-001**: `stacks/copyparty` provides Compose, environment example,
  metadata, preparation, Caddy example, settings example and README, following
  the repository's stack contract.
- **FR-002**: The image is pinned by version and digest in the example. The
  live Arcane project uses an explicit version tag with the Arcane auto-update
  label and `pull_policy: missing`.
- **FR-003**: copyparty publishes no host ports and joins only `ingress-public`.
  FTP, SFTP, SMB and TFTP stay disabled.
- **FR-004**: Logins require username and password (`usernames`). Only the
  administrator account has permissions on the shared volume.
- **FR-005**: The administrator password exists only in Infisical, the private
  delivery cache and the running container's environment. Compose stores the
  account as `$${...}` placeholders that copyparty expands at runtime. The
  container refuses to start when the password is unset or empty.
- **FR-006**: copyparty trusts `X-Real-IP` only from private addresses, and
  every Caddy site for it overwrites that header.
- **FR-007**: Preparation is idempotent, copies examples without overwriting
  and refuses to create a missing data directory.
- **FR-008**: Seafile and OASIS are removed from `stacks/`, recorded in
  `documents/RETIRED-STACKS.md` with migration guidance, and removed from
  examples and generated catalog, topology and site output.
- **FR-009**: The shared Infisical staging helper accepts the copyparty stack.

## Success criteria

- **SC-001**: `make docs-check`, `make metadata-audit` and the focused tests pass.
- **SC-002**: The live acceptance checks in [tasks](tasks.md) pass on both paths.
- **SC-003**: No secret value appears in Git, logs or this specification.

## Out of scope

- Two-way sync, version history and trash. Syncthing and Nextcloud remain.
- Authentik single sign-on for copyparty. WebDAV clients cannot complete a
  browser sign-in; app-local accounts match Seafile and Navidrome.
