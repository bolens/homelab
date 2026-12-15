---
name: gitea-owner-hash-exposure-review
description: "Assess GHSA-frjx-8pcw-8c9q repository-search disclosure of Gitea owner credential metadata with disposable accounts and controlled repositories."
---
# Gitea repository-search disclosure review

Assess GHSA-frjx-8pcw-8c9q, published November 15, 2026. Read the current vendor record before matching versions. It lists versions 28.0.0 through 28.3.0 and a fix in 28.4.0. Verify the deployment's actual release numbering and source revision rather than extending that range to a different branch without evidence.

The reported response exposes owner password-hash material through repository search when a public repository has a combined commit status. Establish repository visibility, status availability and the test user's permissions. Prefer a repository and owner account created specifically for the assessment, with no production credentials or private source.

Compare the relevant search response with the intended public response schema. Check for credential-related property names and nested internal models. Record field names and boolean presence, with values redacted. Stop after establishing the disclosure boundary. Hash cracking, user enumeration and testing recovered credentials require their own explicit scope.

A response without those fields is useful only when the repository and status prerequisites are satisfied. Verify a known matching positive control in a disposable vulnerable instance when needed. Report the tested image, release and fixture, minimal request, exposed property names, patch evidence and post-fix result.

[Vendor advisory](https://github.com/go-gitea/gitea/security/advisories/GHSA-frjx-8pcw-8c9q)
