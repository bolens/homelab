# MobSF implementation plan

The MobSF stack owns Compose, environment, preparation and representative
Caddy configuration. The live operator owns secret delivery, the Cloudflare
Access policy, the tunnel hostname and the connector address.

Reuse the official immutable image and provision a Docker volume owned by the
image's MobSF user. Keep uploads private and retain the local Podman state for
rollback. Use `ingress-sensitive` and require the existing Cloudflare connector
at the Caddy origin. Publish no host ports or dynamic-analysis services.

Verify Restic recovery before changing live state. Validate the public Compose
contract with placeholder credentials. Generate catalog, topology and site
entries from their owning sources.
