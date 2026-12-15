---
name: gitea-repository-init-review
description: "Assess GHSA-6m4f-m9vc-7946 repository auto-initialization race and symlink handling in owned Gitea deployments."
---
# Gitea repository initialization review

Assess GHSA-6m4f-m9vc-7946, published November 15, 2026. Record the running image, Gitea release, Git transport, repository-creation permissions and filesystem layout. Read the vendor record for branch-specific patch evidence. It lists a fix in 28.4.0 and discusses additional older versions tested by its reporter. Preserve that distinction when matching the deployment.

Review the repository auto-initialization and first-push boundary from supplied source or a matched isolated instance. The reported issue combines a creation race, an untrusted checkout and symlink-following during initial README generation. Confirm which initialization paths and write protections exist in the deployed revision.

Use disposable repositories and synthetic configuration for behavioral tests. Run race or symlink reproductions in an isolated Gitea instance. They can alter server-side executable hooks. Creating skills alone does not authorize writing production hooks or modifying application binaries. Use controlled markers and record which process and filesystem boundary the marker demonstrates.

Avoid treating every initialization error as a vulnerability or interpreting container execution as host compromise. Report patch provenance, required user permissions, observed race outcome, affected write boundary and cleanup. Retest ordinary repository initialization and the guarded first-push path after remediation.

[Vendor advisory](https://github.com/go-gitea/gitea/security/advisories/GHSA-6m4f-m9vc-7946)
