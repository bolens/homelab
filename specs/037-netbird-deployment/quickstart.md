# Acceptance guide

1. Render examples with synthetic env/config files in isolated storage.
2. Verify latest stable release tags and immutable registry image digests.
3. Verify the actual Restic snapshot paths and hash an isolated restored config.
4. Compare generated keys with Infisical read-back and private staged config.
5. Verify dashboard, OIDC discovery and native management/signal gRPC through Caddy.
6. Enroll the administrator before unrestricted public access.
7. Verify remote native peers, relay and STUN from an external vantage point.
8. Restart and confirm keys and records persist without an Infisical fetch.
9. Run focused validators, then `make validate`; record skips and existing failures.
10. Remove disposable restores and staging, retaining receipts and live config.
