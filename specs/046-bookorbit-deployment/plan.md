# BookOrbit deployment plan

Use the upstream BookOrbit and PostgreSQL 18 with pgvector images at verified
digests. Keep the database on the Compose network and attach only the app to
the existing ingress network. Keep the four library binds read-only and require
their host directories to exist. Use an optional Compose override for the two
supplemental ebook sources. Persist app data and the database in named
volumes. Keep live paths, hostnames, and Infisical values outside Git.

The stack directory owns Compose, preparation, the environment contract, Caddy,
and operating instructions. Regenerate the catalog and topology from source.
Before publishing, bootstrap the administrator and verify authenticated library
scans and the Caddy origin. Preserve existing tunnel configuration and routes.
