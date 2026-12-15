# Reader improvements

Created: 2026-11-05. Status: implemented and verified.
Source branch: existing shared checkout, preserved without switching branches.
User request: implement the recommended reader improvements and complementary tools.

## User scenarios and testing

1. P1: A trusted reader submits a supported public article. Marreta tries the preferred publisher strategy, then untried available strategies if it fails. A complete failure produces a readable diagnostic without exposing secrets. Tests cover preferred success, failure, empty results and exhausted strategies.
2. P1: Ladder uses FlareSolverr's rendered HTML for configured pages. A controlled solver fixture proves the response is used without a second target fetch. Static resources keep direct retrieval.
3. P2: The owner saves an article in Readeck or Wallabag through protected hostnames. Native application authentication and browser-extension behavior are tested without weakening whole-site access controls.
4. P2: Existing FreshRSS subscriptions use tested full-content extraction where supported. Existing subscriptions and read state survive.
5. P1: Monitoring distinguishes app health from authentication health. Scheduled backups include reader state. Private destinations are denied from URL-fetching services while supported public retrieval still works.

## Requirements

- FR-001: Preserve existing reader configuration, credentials, library data, SSO and Cloudflare Access policies.
- FR-002: Guard and test local patches against immutable upstream sources. Do not track a floating upstream branch.
- FR-003: Deploy independent portable Readeck and Wallabag stacks, with complete Compose, preparation, environment, metadata, ingress and README contracts.
- FR-004: Store newly required secrets in Infisical and verify exact staged/running equality without printing values.
- FR-005: Protect each new whole hostname with existing owner-only Cloudflare Access and Authentik where supported. Keep API protection intact.
- FR-006: Maintain a private representative URL matrix covering success, publisher rejection, archive miss and required login. A publisher block is an expected recorded outcome, not a promise of access.
- FR-007: Verify backups through isolated restores before changing existing persistent services. Preserve all unrelated configuration.
- FR-008: Use existing monitoring and Restic scheduler ownership. Avoid duplicate backup schedulers.
- FR-009: Prove private-network denial using actual service network contexts. Domain filters alone are insufficient.
- FR-010: Regenerate affected catalog/topology outputs and pass focused checks plus make validate.

## Entities

Reader deployment: immutable image, networks, ingress policy, persistent volumes.
Secret: Infisical project/environment/key and private staged representation.
Extraction rule: existing subscription, tested selector, removal selector, preserved feed fallback.
Probe: service, expected classification, observed outcome and private receipt.

## Success criteria

- All four readers pass controlled article or library behavior checks and anonymous ingress denial.
- Existing application records and credentials survive updates.
- New secrets read back equal deployed values, without exposure.
- Monitoring and backup inclusion have explicit evidence.
- Public fetch succeeds and private-destination tests fail in each relevant fetch context.

## Assumptions and edge cases

No new publisher subscription credentials are available. Wallabag can be prepared for supported sites without inventing accounts. Extensions blocked by access gates must be reported accurately. FreshRSS changes require an actual existing subscription and verified selector. Existing unrelated working-tree changes are preserved. Public examples contain placeholders only.
