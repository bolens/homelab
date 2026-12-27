# Tasks

- [x] Record user scope, independent assessments and source/license boundary.
- [x] Trace and implement an explicit opt-in capability patch with refusal tests.
- [x] Verify native DNS domain proof and audit-log collection/retrieval.
- [x] Package pinned source artifacts in a private Harbor image build contract.
- [ ] Update stack contract and run focused plus required repository validation.
- [x] Run isolated image authentication, secret-read and mail regression gates.
- [ ] Review provider trust/redirect details and configure approved integrations.
- [x] Repair canonical tunnel/Caddy route and alternate-host redirect; verify rendered login/assets.
- [x] Verify live backup restoration, deploy private digest and prove preservation.
- [x] Verify local login, SSO, recovery receipt and existing Viewer secret access.
- [ ] Clean this operation's temporary copies and record remaining provider gaps.

Authentik-to-Infisical owner SSO has passed a real authorization-code login and
same-tab reload using the original account and organization. Native domain proof
passed for all six requested domains. Recovery email receipt and the canonical
link origin were confirmed by the owner. Private build sources, credentials and
operational evidence remain outside Git.

Google and GitHub must connect directly to Authentik through separate OAuth
registrations. The user rejected Cloudflare brokering so those login paths remain
independent of Cloudflare. Cloudflare is a separate optional source. These upstream
connections remain pending acceptance.
