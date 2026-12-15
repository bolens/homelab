# Implementation plan

Owners: stacks/alertmanager (Compose, secret staging helper/tests, preparation, environment example, README), stacks/blackbox-exporter (image pin and README). Metadata and ingress retain their existing contracts; generated documentation is regenerated if source changes require it. Private operational state lives outside Git under homelab-private/alerting-infisical-20261106.

Use verified immutable upstream tags for Alertmanager 0.34.2 and Blackbox 0.29.1. Back up quiesced Alertmanager storage and all changed configuration, restore and compare bytes/metadata, then exercise old and candidate native readers on isolated internal networking. Use file-based amtool routing tests; never inject test alerts into production. Validate full Blackbox configuration and representative controlled and real probes.

Deliver the existing Gotify producer key using a single-key Infisical read, private consumer file and fingerprint. Refuse overwrites and changed/missing cache values. The local startup wrapper checks offline before lifecycle actions; normal restart does not depend on Infisical availability. Replace only legacy receiver credential paths. Preserve owning Compose file sets and env interpolation.

Adopt serially with verified rollback material retained. Compare silences, native state loading, route decisions, configuration and probe results. Roll back if preservation fails; report inconclusive evidence. After success remove temporary copies and close authenticated controller. No public ingress, permissive CORS, TLS bypass, credential rotation or synthetic notifications.

Constitution check: independent portable stack examples remain intact; runtime
configuration and credentials stay ignored and outside public artifacts. No
ports, capabilities, privileges or ingress policy were added. Blackbox retains
its existing egress bridge and NET_RAW. Changes do not start services during
preparation. Existing configuration is preserved by preparation and staging
refuses overwrites. Generated documentation uses the owning generators.
