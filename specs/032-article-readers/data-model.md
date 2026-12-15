# Data model

- Ladder configuration: local YAML list of domain rules, mounted read-only, maintained by the operator. No application database.
- Marreta storage: named volume at `/var/www/html/storage/app`, including SQLite rules/admin settings and cached pages. Preserve APP_KEY with the database.
- Infisical secrets: APP_KEY is a Laravel `base64:` key encoding 32 random bytes; ADMIN_PASSWORD is a unique random credential. Deployed raw env file is owner-only and contains no machine identity bootstrap credentials.
- Identity application: unique `ladder` or `marreta` slug, matching HTTPS external host, proxy provider in single-application forward-auth mode, explicit trusted-operator access binding, membership in existing embedded outpost.
- Ingress route: service hostname, Caddy upstream and matching Cloudflare route/DNS. Existing non-reader entries remain unchanged.
