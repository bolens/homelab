---
name: php-november-session-review
description: 'Assess CVE-2026-126714 and CVE-2026-115560 using effective PHP session storage, serializer, upload-progress configuration and application-specific reachability.'
---
# PHP November session RCE review

Assess CVE-2026-126714 and CVE-2026-115560 on the exact owned applications selected by the task. These November 19 advisories are separate from the earlier PHP2Shell fixes. Record the PHP executable and full running build, application dependencies, image digest, worker model and serving SAPI. A CLI php version or INI dump may differ from the FPM pool or Apache module handling requests.

## Applicability

The vendor lists fixes in PHP 8.2.36, 8.3.37, 8.4.28 and 8.5.13. Match the installed branch and distribution backport. Do not extrapolate support or safety to older branches. Review bundled application images separately.

For CVE-2026-126714, determine whether the built-in files session handler is active, untrusted content can enter stored sessions, a replacement write can be interrupted, and the application has relevant deserialization behavior. Alternate storage requires its own implementation evidence. This issue is broader than session upload progress.

For CVE-2026-115560, map all writers and readers of a session store. Review effective session.serialize_handler values, upload-progress settings, storage paths, process permissions and shared-session boundaries across applications, virtual hosts, pools and jobs. Different FPM pools do not necessarily isolate storage. The vendor describes incompatible writer/reader formats combined with upload-progress data and an application gadget chain.

## Validation

Begin with read-only configuration and dependency evidence, then ordinary disposable test sessions. Never publish phpinfo or expose production session records as an inspection shortcut. Verify which process handles a request and whether its actual settings match the collected evidence. Record each prerequisite as confirmed, absent or unknown.

Use a disposable deployment with the same application/runtime configuration and synthetic sessions for interrupted-write or serializer-mismatch reproduction. Obtain explicit task approval for state changes. Preserve the real session store. An error or corrupted fixture establishes neither object creation nor code execution by itself. Record the controlled effect and its executing identity when behavior is demonstrated.

## Remediation and retest

Upgrade the actual worker image/runtime through the normal verified recovery workflow and restart the affected workers. Disabling session.upload_progress.enabled removes one input path but does not repair the partial-write defect or every application-controlled session path. Even after patching, explicitly enabled upload progress requires compatible serializers wherever session data can be shared. Isolate stores when formats differ, and plan session migration or expiry rather than silently reinterpreting existing records.

Retest normal login, logout, upload and session renewal flows and the isolated regression cases. Report build/backport evidence, effective worker settings, store boundaries, application prerequisites, observed impact and remaining gaps. Distinguish affected-with-prerequisites-unknown from reproduced behavior and a verified fix.

Reviewed November 19, 2026. Re-check vendor guidance before use.

- [PHP partial session-write advisory, CVE-2026-126714](https://github.com/php/php-src/security/advisories/GHSA-fm2m-fjf5-v3cp)
- [PHP serializer mismatch advisory, CVE-2026-115560](https://github.com/php/php-src/security/advisories/GHSA-658j-r8rw-q6mx)
- [PHP security releases and changelog](https://www.php.net/ChangeLog-8.php)
