# Data model

- Deployment: server/dashboard image digests, endpoint and ingress protocols.
- Server keys: relay authentication and SQLite encryption, paired with app data.
- Application state: accounts, peers, policies, identity state in `netbird_data`.
- Recovery receipt: snapshot ID, paths, restored hashes and cleanup evidence.

States: prepared, privately verified, enrolled, published, accepted. Publication
requires endpoint placement and protected administrator enrollment.
