# Tasks and evidence

Retrospective. Checked items were verified as described in
[evidence.md](evidence.md). Unchecked items are open.

- [x] Mark Headscale and tailscale-exporter deprecated, remove their examples,
  and regenerate the catalog, topology and Pages output.
- [x] Replace Tailscale and Cloudflare Mesh recovery and listener guidance with
  the dedicated LAN link and NetBird.
- [x] Add the portable Pangolin stack with SNI passthrough, TLS-ALPN, an explicit
  subnet and ignored live state.
- [x] Deploy Pangolin on the ingress host and verify NetBird passthrough locally.
- [x] Store the server secret and setup token in Infisical and verify the server
  secret by hash.
- [x] Owner: forward public TCP 443 to Pangolin and set the administrator through
  the provided script.
- [x] Verify NetBird through the public address and Pangolin certificate
  issuance.
- [x] Create the Local site and registry resource with its bypass rules, verify
  routing before the DNS change, then switch DNS and remove the tunnel route.
- [x] Configure Authentik OIDC with manual provisioning; the owner verified
  sign-in.
- [x] Add the optional Gotify fallback callback overlay and verify the redirected
  path.
- [x] Run strict changed-file validation.
- [x] Back up and restore-verify the live Pangolin `config/` directory (CR-001).
- [x] Push an image layer larger than 100 MB from outside the home network
  (CR-002).
- [x] Confirm real client addresses at the NetBird proxy (CR-003).
- [x] Confirm a signed Gitea delivery to the repointed Gotify callback.
- [ ] Manual: confirm an Audiobookshelf delivery to the repointed callback.
