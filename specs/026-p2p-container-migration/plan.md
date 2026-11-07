# Implementation plan

Owner: current task. Base: 5beb9fe17f57b99755d1a77b55e06744426729e5. Worktree is isolated from unrelated dirty deployment work.

Create four portable stack contracts under stacks/{ipfs,i2p,i2pd,freenet}. Use immutable upstream image references. IPFS/I2P/i2pd use a deliberately admitted external P2P bridge; Freenet may retain host networking for UDP hole punching and loopback-only privileged API. Existing native state stays on its original filesystem and is mounted explicitly, with no parallel writer. Keep existing socket bridges/Caddy authentication. Use relative CPU/block-I/O weights, bounded logs and existing memory ceilings. Preserve user traffic capacity. Lower Java initial heap while retaining max heap.

Inventory code, identities, metadata and payload paths first. Quiesce only the service being backed up/migrated; save cold app metadata to existing Restic and restore/hash-check it. Hash payloads in place. Pull/review image entrypoints and versions before cutover, then migrate one service at a time and prove identity/data and functional access. Disable native startup only after successful replacement, and account for desktop plugin service ownership. Rollback stops the container, restores changed metadata from verified snapshot where needed, and starts prior native unit.

Escrow native identity keys and plaintext credentials without output. Unknown passwords use explicit fill-in markers and carry instructions. All Docker env secrets must be in Infisical; prefer native secret files over environment where supported. Public examples use placeholders.

Constitution checks: portable examples; complete Compose/env/metadata/preparation/ingress/README contracts; user explicitly authorized live operation; app-data-only backup; explicit networking/security; focused validation then make validate and generated catalog/topology from sources. No unrelated dirty files are included.

The final private bridge verification includes Java I2CP binding explicitly enabled inside the container and preserved host loopback IRC/SOCKS/CONNECT ports. DSCP CS1 marks only P2P Internet egress; no firewall allow/deny decisions or hard bandwidth limits change. Actual network scheduling depends on the downstream equipment. A native Yggdrasil router remains responsible for its host TUN; its read-only status frontend has a separately scoped admin-socket mount and denies mutation HTTP routes.

Required source dependency: the existing operator backup contract was untracked in the original checkout. This branch includes `documents/BACKUP-AND-RECOVERY.md` unchanged (SHA-256 457ed2a125b631f0d5d7f3b9e04657e1924e34d1c805b1587ffac9ec4cc544af) so the portable stack links and operational rules are complete. The original checkout and its unrelated edits were preserved.
