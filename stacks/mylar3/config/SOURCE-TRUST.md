# Source trust for Root and child helpers

Root helpers and their container children run only reviewed source bytes. They
check this with SHA-256 pins: a module records the hash of each file it loads,
and the Parent and installer check plan references against reviewed hashes.

## Pins are generated

`scripts/refresh-mylar-pins.py` finds every hash in a tracked Mylar source or
JSON manifest that names another tracked file, and records it in `PIN-MAP.json`.
New files count before they are staged; merge and editor leftovers (`*.orig`,
`*.rej`, `*.bak`, `*.swp`, `*~`) are left out.
After any edit, `make mylar-pins` rewrites the stale pins, repeats until nothing
changes, and regenerates `SOURCES.json`. `scripts/validate-repo.sh` fails when a
pin, the map or `SOURCES.json` is stale. Historical records and fixture snapshots
are excluded, so they keep the hashes of earlier versions.

Never edit a pin by hand, and never stamp a hash into source at install time: if
a value is the hash of a reviewed file, pin it; if it is a fact about one
installation, put it in that installation's config.

## One-manifest loader

`SOURCES.json` lists `{"path", "sha256"}` for every tracked file under
`stacks/mylar3/config`. `source_trust.Sources(root, trust_root)` opens it by
descriptor, checks it against `trust_root` (the manifest's SHA-256, the only hash
a caller holds), and serves:

- `read(name)`: verified bytes, read through no-follow descriptors;
- `load(name)`: a module executed from those bytes;
- `sha256(name)`: the reviewed hash, for checks across a process boundary;
- `verify_unchanged()`: proof that every directory and file read is unchanged.

## Status

- Generated pins (`make mylar-pins`) replace hand-edited hashes everywhere.
- The configured archive route installs reviewed bytes unmodified and keeps
  install-time facts in `INSTALL-CONFIG.json` (below).
- The T034 Root backup helpers are host-only sources, installed beside the
  Parent with the NFS helpers (`EXPECTED_HOST` in the installer) and checked
  against the Parent's generated `APPDATA_HOST_SOURCE_PINS`. This reuses the
  installation the Parent already verifies.
- `source_trust.Sources` is ready for Root code that reads from a repository
  checkout rather than an installation. Existing loaders keep their descriptor
  checks and generated pins until they are next rewritten.

### Admission overlay (deliberately kept)

The repository `publication_reader_admission.py` is also the base admission in
the published Mylar image, and it refuses every Parent (`PARENT_SHA = None`).
The installer's overlay, with exactly `PARENT_SOURCE` and `PARENT_SHA` changed,
is what authorizes one installed Parent at one child path, and the Parent
verifies that the overlay is the base plus those two edits. A static value would
make the published image admit a Parent by default, so the overlay stays.

## Configured archive route

Installing the reviewed bytes unmodified removes the reason for stamping. Every
hash the installer used to write into a copy (`PARENT_SOURCE_SHA`, `ACTION_SHA`,
`PRODUCER_SHA`, `TERMINAL_PRODUCER_SHA`, the producer's `PINS`, the backup
action's helper pins) is now the hash of a reviewed repository file, so it is an
ordinary pin that `make mylar-pins` keeps current.

The values that really are install-time facts move to `INSTALL-CONFIG.json`:

- `child_control_source_sha256`: enables the child control projection;
- `worker_observation`: the worker observer profile, image ID and image metadata
  original, or `null`.

The installer writes it beside the installed sources and lists it in the output
refs. `genuine_plan13_producer` re-derives the whole installation as before, then
loads the Parent and calls `install_configure(config)` with the verified bytes.
An unconfigured Parent keeps its refusing defaults, and `install_configure` runs
at most once per loaded module.

Only the admission overlay is still rewritten; see above.

The archive Parent no longer rewrites the NFS UID child at run time either.
`comic_nfs_uid_child.py` pins the reviewed active Parent and lease session
itself, and the Parent copies the reviewed bytes into the operation.

## Routes configured outside the repository

`comic_retained_pack_parent.py`, `comic_retained_standalone_parent.py`,
`comic_retained_standalone_action.py` and `retained_pack_control.py` keep `None`
defaults that private edition builders fill in. Those routes passed live
acceptance as built, so they move to this model only when they are next
re-qualified. `comic_negative_nfs_active_parent.py` already takes its values
from the verified source cohort at run time rather than from stamped source.
