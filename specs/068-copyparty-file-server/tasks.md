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

- [ ] T101 Create the copyparty Infisical project and generated administrator
  password; verify read-back by fingerprint only.
- [ ] T102 Create the Arcane project on the primary host with an owner-only
  credential cache; verify the container is healthy and the command holds only
  placeholders.
- [ ] T103 Add the private Caddy snippet and reload Caddy after validation.
- [ ] T104 Add the tunnel public hostname and proxied DNS record.
- [ ] T105 Add the NetBird custom zone with the same distribution groups as
  existing application zones.
- [ ] T106 Verify sign-in, upload, WebDAV and anonymous denial over the public
  and private paths.
- [ ] T107 With the owner's approval, remove the Seafile and OASIS containers,
  volumes, Caddy snippets, relay, tunnel routes and DNS records.
