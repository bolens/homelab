# Tasks and evidence

- [x] Add complete portable stack contracts with pinned images. See stacks/mornye and stacks/navidrums.
- [x] Verify recovery point and NFS mount before live deployment. Shared Caddy configuration matched the previously isolated-restored snapshot. Mornye rename used a quiesced app-data snapshot and restored SQLite integrity checks.
- [x] Configure owner-only ingress. Both hosts challenge anonymous requests and deny forged-identity origin requests. No application host ports are published.
- [x] Verify app health, LOSSLESS settings, rootless download writes and owner browser UI. Mornye Spotify search returned 50 tracks. Existing application volume survived rename.
- [x] Check provider availability. Mornye upstream health reports lossless providers available. Navidrums has no configured provider: documented Qobuz and HiFi hosts fail DNS, another public HiFi endpoint returns HTTP 429. Full audio downloads remain unverified.
- [x] Regenerate catalog, topology and Pages output. Isolated preparation repeat-run and Compose rendering pass. make validate passes. Existing optional PostHog generated bundle is skipped. Existing Stoat and Unbound preparation advisories remain.
- [x] Verify final quiesced Restic recovery snapshot, restart both services and remove disposable operation artifacts. Restored all three SQLite databases and checked integrity. Restored configuration bytes match both stacks. Compact receipts and Restic snapshots retained, source clones and disposable restores removed.

Private operational receipts hold Access application IDs, snapshot coverage, restore checks and browser evidence. Runtime configuration and credential caches remain ignored. No Spotify credentials or new secret environment variables were needed. No Infisical secrets were changed.

## Local library tools follow-up

- [x] Reproduce missing Chromaprint error in the owner browser. Upstream includes shared library and bindings but omits fpcalc. Original image fails the generated-audio duplicate regression.
- [x] Add a pinned-package derived image and native fingerprint regression, with allowlisted build context and custom-image CI inventory. Derived build passes.
- [x] Add optional read-only mounts for six dedicated music sources under the approved home directory. Preparation checks existing paths and refuses missing sources without creation. Repeat runs preserve settings.
- [x] Verify deployed folder picker, fingerprint UI, media inventory/hash samples and final app-data recovery point. Six sources appear in the browser, fingerprint scan completes, app records match the prechange restore, and final complete app-data restore passes SQLite integrity. Runtime configuration bytes restore exactly. Temporary restores and extracted source were removed, with receipts and Restic snapshots retained.

Validation detail: `make validate` passes after the local-tools changes. The broader custom-image inventory suite has one existing worktree failure because unrelated vendored/untracked Dockerfiles are absent from its publication decisions. Mornye's new image is included in the inventory. No unrelated image decisions were changed.

The music preservation check covers sizes and modification times for 6,068 existing files plus full hashes of two bounded audio samples. This is a read-only exposure change and no full-library content hash or destructive media action was performed. Application database integrity and record counts match the complete prechange restore, including SQLite companions.

The follow-up standardizes the writable download bind to the dedicated Mornye directory. The previous empty directory was renamed with no-overwrite semantics. The container path remains `/downloads`, and the optional read-only source alias remains `/home/mornye/music-downloads/mornye`. Rootless download writes and owner-browser source names were verified.

## Main library and source labels

- [x] Extend optional preparation, environment and mount metadata for a read-only main music library source. Keep existing container paths and writable download destination unchanged.
- [x] Build and verify the pinned-source label patch for `usenet` and `main library`, preserving unrelated labels and every path.
- [x] Deploy after the verified quiesced app-data restore. Verify owner browser labels and library picker, read-only mount, media inventory/hash samples and retained recovery point.

Main-library follow-up evidence: the owner browser displays `usenet` and `main library`; the latter maps to the existing library through a read-only bind. All 94,876 inventoried library files retain sizes and modification times, and two full audio sample hashes match. Native app integrity and record counts match the isolated prechange restore. Build label tests and `make validate` pass. Final configuration bytes restore exactly. Disposable restores and the full filename inventory were removed, while compact receipts and Restic recovery points remain.
