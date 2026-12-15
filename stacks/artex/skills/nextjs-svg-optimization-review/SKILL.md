---
name: nextjs-svg-optimization-review
description: "Assess CVE-2026-96889 in Next.js SVG image optimization using deployed Next.js and sharp versions, libc, route configuration and controlled fixtures."
---
# Next.js SVG image optimization review

Assess CVE-2026-96889, tracked by GHSA-2464-fhr4-w9xw, on the owned application identified in the task. Record the application image, running Next.js version, resolved sharp dependency and libc implementation. Inspect the installed dependency tree or lockfile belonging to that image. A framework version inferred from an HTTP header is preliminary evidence.

Consult the vendor advisory for the current affected ranges. The published fixes are Next.js 15.5.28 and 16.4.1, or sharp 0.35.5 and later. The documented memory-related RCE concerns image optimization on glibc-based Linux. Verify the transitive runtime dependencies and distribution patch status before making a conclusion.

Establish whether the application runs a Next.js image-optimization server. A statically exported frontend served by another process can have a different exposure. Inspect images configuration, custom loaders, optimization settings, permitted remote sources and SVG processing. Trace whether an authorized test image can reach the relevant processing path through normal application functionality.

Use a small benign SVG fixture at an operator-controlled location or an approved upload path to identify the processing route. Avoid probing private address ranges or arbitrary external hosts through image fetching. An endpoint response alone does not establish that the affected upstream component decoded the image.

For an active memory-corruption reproduction, use an isolated instance of the same image with synthetic application data. An invasive live test requires an explicit task allowance for potential process failure and data disclosure. Keep controlled test markers separate from production secrets and record availability impact independently from RCE.

Report resolved framework and image-library versions, libc evidence, actual optimization and SVG reachability, patch evidence and test outcome. Distinguish patched, affected and reachable, affected with uncertain reachability, and inconclusive. Retest ordinary images and the original controlled SVG route after a fix.

[Next.js vendor advisory](https://github.com/vercel/next.js/security/advisories/GHSA-2464-fhr4-w9xw)
