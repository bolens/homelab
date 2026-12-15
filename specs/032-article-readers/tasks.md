# Tasks: Article readers

## Phase 1: Setup

- [x] T001 Record requirements and acceptance in specs/032-article-readers/spec.md.
- [x] T002 Research releases, native auth, browser protocols and runtime constraints in specs/032-article-readers/research.md.

## Phase 2: Foundation

- [x] T003 Define ownership, recovery sequence and access matrix in specs/032-article-readers/plan.md and contracts/ingress.md.
- [x] T004 Verify private shared-service configuration/database backups and baseline before mutations; record sanitized status in specs/032-article-readers/evidence.md.

## Phase 3: US1 Ladder

**Goal**: Independent authenticated Ladder deployment reusing the existing challenge solver.
**Independent test**: URL form and controlled article fetch work; anonymous fetching is denied.

- [x] T005 [US1] Add complete portable contract under stacks/ladder/ including local rules and shared solver configuration.
- [x] T006 [US1] Configure scoped Authentik provider, Caddy route and Cloudflare hostname privately; verify all anonymous paths and intended operator access, then record in specs/032-article-readers/evidence.md.
- [x] T007 [US1] Start only the new Ladder service and verify shared solver DNS and controlled retrieval; record in specs/032-article-readers/evidence.md.

## Phase 4: US2 Marreta

**Goal**: Independent authenticated Marreta deployment with private compatible browser and persistent state.
**Independent test**: Reader/admin/browser work, secrets match managed source and state survives recreation.

- [x] T008 [US2] Add complete portable contract under stacks/marreta/ with required private raw secrets file and digest-pinned browser.
- [x] T009 [US2] Store new APP_KEY and ADMIN_PASSWORD through authenticated Infisical API and stage private file; verify retrieval without value disclosure and record in specs/032-article-readers/evidence.md.
- [x] T010 [US2] Configure scoped Authentik/Caddy/Cloudflare objects, deploy only new Marreta services and verify native browser/admin operation; record in specs/032-article-readers/evidence.md.
- [x] T011 [US2] Verify Marreta backup by isolated restore, recreate only application and compare persistent state; record in specs/032-article-readers/evidence.md.

## Phase 5: US3 Portable maintenance

**Goal**: Public examples remain reproducible and preserve configuration.
**Independent test**: Isolated preparation and exact Compose fixtures pass; generated discovery lists both apps.

- [x] T012 [US3] Add isolation/preservation checks in scripts/tests/test_article_reader_preparation.py and verify original Compose env-file paths and missing-secret refusal.
- [x] T013 [US3] Add both stack names to documents/topology.yaml, regenerate catalog/topology/site with owning generators and review task-only changes.

## Runtime compatibility follow-up

- [x] T016 [US2] Add guarded Guzzle HEAD compatibility patch and native original/fixed HTTP regression in stacks/marreta/patches/ and Dockerfile; build the image successfully.
- [x] T017 [US2] Correct the WebSocket URL and exact PHP Origin allowance in stacks/marreta/stack.env.example and docker-compose.yml; verify the native application browser strategy.
- [x] T018 Register the new image in .github/custom-images.json and document it in documents/CUSTOM-IMAGES.md; verify selection/publication against public source inputs.

## Phase 6: Final verification

- [x] T014 Run focused validators then make validate; record skips/unrelated failures in specs/032-article-readers/evidence.md.
- [x] T015 Verify existing shared ingress/identity entries survived, remove only verified operation-created backup/restore scratch and finish specs/032-article-readers/evidence.md.

## Dependencies

Setup -> Foundation -> US1 and US2 -> US3 -> Final verification. US2 secret delivery requires authenticated Infisical write access. Shared backup restoration precedes shared mutations.

## Parallel opportunities

Read-only upstream research can run beside local inventory. Ladder and Marreta contract files are independent, but this task serializes writes to shared outputs and live infrastructure.

## Implementation strategy

Complete each stack's public contract, validate in isolation, then deliver protected live routes. Do not publish an unauthenticated interim proxy or declare deployment complete from Compose rendering alone.

## Explicit operational follow-up

- [x] T019 [US3] Add whole-host Cloudflare Access for both deployed readers using the existing owner allow policy; verify API read-back, unchanged existing applications and eight public authentication redirects. Record in specs/032-article-readers/evidence.md.
- [x] T020 [US2] Diagnose the supplied publisher URL using current service state and native fetch results; record the external fetch limitation separately from service health in specs/032-article-readers/evidence.md.
