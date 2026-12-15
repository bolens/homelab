---
name: openssh-musl-authentication-review
description: 'Assess CVE-2026-123158 on owned SSH services using the actual libc, PAM mode, effective authentication configuration, account-state metadata and package patch evidence.'
---
# OpenSSH musl authentication-bypass review

Assess CVE-2026-123158 only against explicitly selected owned SSH services. This issue concerns Linux musl configurations without PAM, including affected Alpine SSH-server packages. An Alpine image without a running SSH daemon is not an exposed SSH service. Do not infer applicability to a glibc/PAM host from an OpenSSH version string alone.

## Establish prerequisites

Record the actual running sshd build, distribution package revision, libc and effective PAM mode. Review the current Alpine branch's fixed-package record or the relevant vendor backport. OpenSSH 10.6p2 includes the upstream workaround. Updating a package without replacing the running daemon is insufficient evidence of remediation.

Inspect effective PasswordAuthentication, UsePAM, account-access rules and Match blocks for the selected connection context. Use authorized configuration exports and account-state metadata to establish whether relevant disabled-password markers and supporting password-hash types exist. Do not collect real hashes, passwords or the complete shadow database as proof. Review root-login policy separately; server-level exposure does not establish that root login is permitted.

Map the actual SSH endpoint and allowed VPN/LAN/WAN vantage. A web reverse-proxy route does not describe SSH reachability. Keep network isolation, SSH authentication and post-login privilege boundaries separate.

## Controlled verification

Begin with build, configuration and account-state evidence, plus ordinary connectivity using an existing authorized test account. Reproduce the bypass only in a disposable matched server with synthetic accounts, test credentials and explicit task approval. Do not try arbitrary real account names or perform password spraying. Use the current vendor reproduction guidance for the controlled environment and capture the authentication result and identity without inspecting unrelated files.

Do not modify live root-login settings, account markers or PAM configuration to satisfy a reproduction prerequisite. An unaffected build or absent prerequisite can establish non-applicability with evidence. A banner, scanner flag or account marker alone cannot establish bypass.

## Remediation and retest

Apply the vendor's patched package and restart sshd under the normal recovery workflow, keeping an independent recovery session and transport available. Where patching is delayed, the vendor documents disabling password authentication as a temporary measure. Verify key-based recovery access before an authentication change and confirm the effective configuration for the intended client context afterward.

Retest allowed key/password workflows according to the intended policy and rejection of the isolated bypass case. Report the full package build and running daemon, libc/PAM evidence, authentication and account prerequisites, tested network path, observed outcome and remaining gaps. Preserve existing account state and avoid automatic changes during assessment.

Reviewed November 19, 2026. Re-check distribution fixes and upstream notes before use.

- [Alpine security tracker, CVE-2026-123158](https://security.alpinelinux.org/vuln/CVE-2026-123158)
- [Alpine SSH password-authentication advisory](https://alpinelinux.org/posts/2026-11-05-openssh-password-authentication-bypass/)
- [OpenSSH 10.6p2 release notes](https://www.openssh.org/releasenotes.html#10.6p2)
