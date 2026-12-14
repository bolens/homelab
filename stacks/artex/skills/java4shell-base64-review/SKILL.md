---
name: java4shell-base64-review
description: 'Assess Java4Shell CVE-2026-114938 on owned Java services using actual JVM builds, CPU/JIT prerequisites, Base64 decoder reachability and vendor patch evidence.'
---
# Java4Shell Base64 decoder review

Use this skill for CVE-2026-114938, publicly called Java4Shell, disclosed November 17, 2026. Confirm the task's exact owned origins, allowed operations and network vantage before assessment. Use the configured scoped inventory and inspector tools when useful. Inventory alone does not establish vulnerability.

## Establish applicability

Identify the Java executable actually serving each application, including bundled JREs, container runtimes and vendor appliances. Record Java vendor, full build string, runtime path, architecture, application version and image digest. A host-installed JDK or build-stage compiler may differ from the running JVM. Use scoped runtime/configuration evidence or request a curated host export when the assessment runner lacks access.

The reported defect is in the x86-64 HotSpot Base64 decoder intrinsic. Research identifies affected OpenJDK code from 17.0.6, with vendor backports and special builds requiring separate checks. Oracle also identifies its 8u511b33-perf build. Do not infer that every Java 8 or 11 distribution is affected, or decide patch status from the major version alone. Match the precise vendor build and its security advisory.

Verify the CPU features exposed to the JVM, including inside its VM or container: avx512f, avx512bw, avx512vbmi and bmi2. Hardware-family names alone are insufficient because virtualized flags and effective JVM settings can differ. This hardware-specific path does not apply to native ARM64 execution. Inspect the running JVM's effective Base64-intrinsic, AVX and relevant compilation configuration. Starting a new java process with default flags does not prove the settings of the application process. Record unavailable evidence as unknown.

## Trace the application path

From supplied source, dependency information and ordinary controlled requests, identify whether untrusted input reaches the affected JDK Base64 decoder. Examine authentication/header parsing, tokens, uploads, message consumers and binary-data interfaces as applicable to the selected service. Distinguish basic, URL-safe and MIME decoder usage and library implementations. A Base64 field in a request is not proof that the affected intrinsic executes.

Separate unauthenticated and authenticated reachability and preserve proxy-versus-origin observations. Do not bypass target gates or expand to discovered hosts. Keep three conclusions separate: an affected build, the required hardware/runtime path, and demonstrated application reachability. An HTTP error, generic scanner match or JVM crash alone does not prove remote code execution.

## Validate and remediate

Use small valid fixtures for ordinary path mapping. Perform malformed-input or memory-corruption reproduction in a disposable, version-matched instance with synthetic data, explicit resource limits and crash collection. Follow the current vendor/research reproduction guidance only within the authorized task. No production crash or account-impacting test is implied by installing this skill. Preserve originals and collect the minimal evidence needed to distinguish decoder failure, availability impact and any demonstrated controlled effect.

Prefer a vendor-supported patched runtime and application image. Microsoft lists fixed builds 17.0.21.1, 21.0.13.1 and 25.0.5.1. These are Microsoft build references, not universal version thresholds for all vendors. Re-check branch/build/backport status, including application-bundled runtimes, at assessment time. Replace the actual runtime and restart the affected JVM through the normal verified recovery workflow.

If immediate patching is unavailable, review the vendor's temporary flags: disabling UseBASE64Intrinsics, or restricting x86-64 AVX with -XX:UseAVX=2. Some builds require -XX:+UnlockDiagnosticVMOptions before -XX:-UseBASE64Intrinsics. Verify flag support and effective values on the exact runtime and restart deliberately. Do not apply the x86-specific AVX option to ARM. Account for performance and compatibility changes. Boundary filters may reduce selected input paths without correcting the JVM defect.

Retest the actual running image/build, effective mitigation settings, selected normal application workflows and the isolated regression case. Report patched, mitigated, affected with prerequisites unresolved, reproduced, not applicable with evidence, or inconclusive. Include exact build, CPU/flag evidence, decoding path, authentication context, observations, remediation and remaining gaps.

## Sources

Reviewed November 19, 2026. Re-read vendor guidance before use.

- [Microsoft November 2026 update and fixed builds](https://devblogs.microsoft.com/java/java-openjdk-november-2026-critical-patch-update/)
- [Oracle November 2026 Critical Security Patch Update](https://www.oracle.com/security-alerts/cspunov2026.html)
- [Original Java4Shell research and hardware prerequisites](https://calif.io/java4shell)
- [OpenJDK November 17 advisory](https://openjdk.org/groups/vulnerability/advisories/2026-11-17) (access may be restricted; verify through the runtime vendor when unavailable)
- [CERT-EU applicability and temporary mitigation guidance](https://cert.europa.eu/publications/security-advisories/2026-021/)
