---
name: immich-svg-processing-review
description: "Assess GHSA-q89f-h332-8q2h authenticated Immich SVG processing and ImageMagick coder-policy exposure."
---
# Immich SVG processing review

Assess GHSA-q89f-h332-8q2h, published September 28, 2026. Read the current vendor record. Its reviewed version identifies Immich 3.2.2 and a fix in 3.2.4. Match the actual server image and bundled image-processing dependencies, including any vendor backport.

Establish the authenticated upload path, accepted SVG handling, thumbnail worker and effective ImageMagick coder policy. Review supplied image configuration or a matched isolated instance. A benign SVG upload can show processing behavior, while code execution requires stronger evidence. Keep parser selection, policy enforcement and observed impact separate.

Use synthetic images under a disposable test account. Reproduce coder escape or executable-file writes only in an isolated container with synthetic data. The published proof of concept changes a container binary, so evaluate its effects before execution. Existing photo libraries and uploaded originals remain protected. Upload or processing permissions do not imply permission to overwrite application executables.

Record version and policy evidence, the processing route, the synthetic test marker, actual impact and cleanup. Report container-level execution with the process privilege actually demonstrated. Retest both the guarded SVG path and ordinary thumbnail generation after the fix.

[Vendor advisory](https://github.com/immich-app/immich/security/advisories/GHSA-q89f-h332-8q2h)
