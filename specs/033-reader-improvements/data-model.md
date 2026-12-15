# Reader data ownership

Each application owns its library and SQLite state. Marreta also owns cached articles and publisher rules. Ladder owns only operator configuration and rules. FreshRSS subscriptions, read state and entries remain within its existing volume. Infisical owns secrets, private raw env files are deployment snapshots. Authentik owns identity policies/providers, Cloudflare Access owns the outer hostname policy. Kuma owns monitor history and notification associations. Restic retains scheduled encrypted snapshots.

Validation: no duplicate secret keys, exact stored/staged/running equality, preserved original library records/files, SQLite integrity, additive identity and monitor changes. Config transitions are candidate -> verified -> installed -> behavior checked, with prior state retained until closure.
