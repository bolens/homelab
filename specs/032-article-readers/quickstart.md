# Acceptance checks

1. Run isolated preparation tests and render both Compose files with their public setting/secret examples in a temporary tree. Missing required secret file must fail.
2. Audit metadata and preparation, regenerate catalog/topology/site, then run `make validate` and record optional skips and unrelated failures.
3. Record authorized deployment and verified backup/restore evidence privately before shared mutations.
4. Confirm Ladder uses the existing solver and Marreta's private browser answers a real CDP request.
5. Check both HTTPS hostnames and fetch/admin paths anonymously. Confirm Authentik requires sign-in, identity policy allows only the intended operator, and upstream UI works after authentication.
6. Authenticate to Marreta admin, back up and restore-check its SQLite/storage state, recreate only Marreta, and compare persisted state.
7. Compare all pre-existing ingress/outpost entries with baseline and record DNS/tunnel results. Keep actual secrets, hosts and private evidence outside public feature files.
