# Tasks

- [x] Complete portable stack contract and focused validation.
- [x] Stage Infisical credentials and TLS material privately.
- [x] Deploy pinned image on the host; verify authenticated TLS and intended reachability.
- [x] Install/configure host and three guest clients, retaining runtime secrets outside Nix store.
- [x] Verify text/image/file round trips and restart persistence.
- [x] Disable overlapping bridges after success, finish docs and clean temporary artifacts.

Validation: `make validate` passed. All 36 directed text/image/file checks passed.
Maple reboot verified client startup, SMB auto-mount, Desktop launcher, and wallpaper.
Windows Startup link and detached running client verified; Windows was not rebooted.
Cedar generation 5 is active with Plasma Wayland and Breeze Dark.

Final Compose recreation completed after host administrator authentication.
Live inspection confirmed only the server certificate and leaf key are mounted,
the published listener is limited to 192.168.122.1:5033, and the private-network
systemd unit and scoped DOCKER-USER rule are active. Authenticated HTTPS and a
Bamboo-to-Cedar clipboard transfer passed after recreation. Maple remains off.
