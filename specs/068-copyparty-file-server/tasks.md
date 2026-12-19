# Tasks: copyparty replaces Seafile and OASIS

Status key: `[x]` verified, `[ ]` open, `[~]` skipped or partial (reason given).

## Repository

- [x] T001 Add `stacks/copyparty` with Compose, Infisical override, settings,
  environment, metadata, preparation, Caddy example and README (FR-001–FR-007).
- [x] T002 Test the pinned image in a disposable rootless daemon: config-file
  `${VAR}` in `[accounts]` is not expanded; command-line `${VAR}` is; unset
  password refuses to start; empty password is refused by the entrypoint guard;
  anonymous listing is empty and WebDAV returns 401; the administrator can upload,
  read and use WebDAV; the stored command holds only placeholders.
- [x] T003 Add copyparty to the shared Infisical staging helper (FR-009).
- [x] T004 Remove `stacks/oasis`, `stacks/seafile` and the Seafile contract test;
  record both in `documents/RETIRED-STACKS.md`; remove them from examples
  (FR-008).
- [x] T005 Regenerate catalog, topology and Pages output.
- [x] T006 Add `scripts/tests/test_copyparty_contract.py` and run it from
  `scripts/validate-repo.sh`.
- [x] T007 `make docs-check`, `make metadata-audit`, `make pages-check`,
  `make hygiene-audit` and `make validate` pass. The existing `test_actor`
  failure does not change the exit code.

## Live deployment

- [x] T101 Create the copyparty Infisical project and generated administrator
  password; verify read-back by fingerprint only. The staged cache matches the
  vault fingerprint.
- [x] T102 Create the Arcane project on the primary host with an owner-only
  credential cache; verify the container is healthy and the command holds only
  placeholders. The project uses an explicit version tag, the auto-update label
  and `pull_policy: missing`. It serves the NAS media export as the export's
  owner, with the database enabled but no startup scan, hashing or tag reads
  (see the README's large-share settings).
- [x] T103 Add the private Caddy snippet and reload Caddy after validation.
  The retired Seafile and OASIS snippets were moved to private preimages.
- [x] T104 Add the tunnel public hostname and proxied DNS record. The Seafile
  hostname was removed from both host tunnels and its DNS record deleted; all
  other ingress rules are unchanged against the saved preimages.
- [x] T105 Add the NetBird custom zone with the same distribution groups as
  existing application zones. The Seafile and OASIS zones were deleted. The
  temporary operator token was discarded afterwards.
- [x] T106 Verify sign-in, WebDAV and anonymous denial over the public and
  private paths. Both serve publicly trusted certificates. Anonymous and
  wrong-username requests get no permissions and WebDAV 401; the administrator
  gets full permissions and WebDAV 207. copyparty logs the real client address
  on both paths. Live checks were read-only against the media share; uploads
  were verified in the disposable test (T002).
- [x] T107 With the owner's approval, remove the Seafile and OASIS containers,
  volumes, Caddy snippets, relay, tunnel routes and DNS records. Grove's
  deployment keeps its other services; its Caddy was restarted to drop the
  Seafile site. OASIS had no running containers, volumes, tunnel route or
  public DNS record.
