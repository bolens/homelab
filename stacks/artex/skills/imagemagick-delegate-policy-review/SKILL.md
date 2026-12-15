---
name: imagemagick-delegate-policy-review
description: 'Assess ImageTragick2 VU#580079 through actual ImageMagick consumers, effective coder/delegate policies, processing identities and isolated file-access canaries.'
---
# ImageMagick delegate and ImageTragick2 policy review

Review CERT/CC VU#580079 on selected owned upload, thumbnail, document or AI image-processing paths. CVE-2026-65640 refers to a related WordPress report; do not label every ImageMagick integration with that product-specific CVE. Record the application's actual image-processing backend first. A sharp/libvips-only path or an installed but unused ImageMagick package does not establish this exposure.

## Identify the processing boundary

Record the running application and image, ImageMagick build, wrapper-library version, effective policy.xml files, coder/delegate availability and any Ghostscript involvement. Inspect the processing identity, writable mounts and temporary-storage boundaries using scoped configuration evidence. Request an operator export when the agent lacks host access rather than broadening privileges.

The reported families concern dangerous coder invocation through SVG and PostScript content detection that invokes Ghostscript. Applicability depends on effective formats, delegates, policy and application behavior. File extensions and declared MIME types do not fully describe the processing path. Treat frontend sanitization and the backend policy as separate controls.

## Validate with disposable evidence

Trace direct uploads, remote image imports, queued conversions and agent-driven preprocessing only when included in the task. Start with valid image fixtures and ordinary transformation requests to establish which backend runs. Compare supported and unsupported formats without targeting production files.

Use a disposable matched integration and dedicated canary directory for policy-bypass or file-access validation. Test only synthetic files whose contents and ownership are known. Record the input path, invoked backend, process identity, intended denial and controlled observed effect. Unauthorized reading, writing and code execution are separate outcomes; do not infer one from another. Account for shared temporary directories, cache workers and asynchronous jobs when confirming isolation and cleaning up fixtures.

## Remediation and retest

Follow the integrating application's vendor advice. A library upgrade alone may leave an unsafe application-supplied policy in place. Allow only formats and operations the application needs, constrain delegates and temporary storage, and minimize the processing identity's access. Review compatibility before disabling formats used by real document or media workflows.

Verify the policy actually loaded by the worker, not just the existence of a policy file. Retest allowed transformations and rejection of prohibited coder/delegate paths in the isolated regression. Preserve original media and application records. Report the applicable advisory/product identifier, actual backend, effective policy, boundaries, observed controlled behavior and remediation gaps. Keep a missing dependency or unverified processing path inconclusive rather than declaring a vulnerability.

Reviewed November 19, 2026. Check application-specific advisories and effective policy documentation before use.

- [CERT/CC ImageTragick2, VU#580079 and related product reports](https://kb.cert.org/vuls/id/580079)
- [ImageMagick security policy documentation](https://imagemagick.org/security-policy/)
