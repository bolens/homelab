# Mylar3

Automated comic book downloader (CBR/CBZ) for Usenet and torrents. Tracks
series, fetches new issues via NZBGet or qBittorrent, and organizes them into
`/data/comics`.

**Homepage:** https://mylarcomics.com  
**GitHub:** https://github.com/mylar3/mylar3  
**Docker (LinuxServer):** https://docs.linuxserver.io/images/docker-mylar3  

Access via Caddy at **https://mylar3.yourdomain.com** (or your configured hostname).

## Quick start

1. Copy `stack.env.example` → `stack.env` (optional: set `PUID`, `PGID`, `TZ`).
2. Confirm `MYLAR3_MEDIA_PATH` (default `/mnt/unraid/media`).
3. Ensure the **usenet** and **torrents** networks exist (same as Sonarr/Radarr). Create them if needed: `docker network create usenet` and `docker network create torrents`. For external networks/volumes and one-time setup, see [SHARED-RESOURCES.md](../../documents/SHARED-RESOURCES.md).
4. From the stack directory: `docker compose --env-file stack.env up -d`.
5. In the web UI: add download clients (NZBGet at `nzbget:6789`,
   qBittorrent at `qbittorrent:8080`), add indexers, then set Comic Location
   to `/data/comics`. Set **NZBGet Download Directory** to
   `/data/downloads/usenet/completed/comics`. Enable the API and generate its key
   under Settings so the container can check worker health.

**Arcane:** Set the environment variables and ensure the external networks
exist. The published image includes the fixes and interface enhancements; no
checkout or source-code bind mounts are needed on the Docker host.

## Integration with Komga

Point Mylar3's Comic Location at `/data/comics`. Komga can continue mounting
the corresponding host directory independently.

Komga's optional [comic normalizer](../komga/README.md#automatic-comic-conversion)
can normalize CB7, CBT, and other archive formats already in the shared library.
Its optional Mylar integration rechecks affected series after changing a file's
extension. This complements Mylar's download post-processing; it does not add
new search providers or change the supported download formats in Mylar itself.

## Configuration

| Item | Details |
|------|---------|
| **Access** | Via Caddy only (no host port; reverse-proxy to `mylar3:8090`) |
| **Networks** | `ingress-admin` (Caddy), `usenet`, `torrents` (download clients) |
| **Images** | Qualified GHCR recipe image selected by `MYLAR3_IMAGE` (see below) |
| **Storage** | `mylar3_config` → `/config`, `${MYLAR3_MEDIA_PATH}` → `/data` |

## Caddy reverse proxy

Add a site block for the Mylar3 hostname (e.g. `mylar3.yourdomain.com`):

```
mylar3.yourdomain.com {
	reverse_proxy mylar3:8090
}
```

## Health and monitoring

Configuration loading retains cache and DDL originals. The `CLEANUP_CACHE` and
`CLEANUP_STRAYS` settings are preserved, but their automatic configuration-time
deletions are deferred; source cleanup remains owned by verified post-processing.

DDL cache admission defaults to **20 GiB** across Mylar's configured cache and DDL
locations, with **5 GiB** of filesystem free space reserved. Set
`ddl_cache_max_gib` and `ddl_cache_min_free_gib` in Mylar's `[DDL]` configuration
to whole GiB values from 1 through 4096. Nested locations are counted once;
retained downloads, partial files, extraction stages and Mega temporary files
all count. Mega temporary plaintext stays in the configured cache rather than
the container's writable `/tmp` layer. The runtime image preserves the checked
Mega library and verifies its allocation guard in the final build stage. New HTTP and extracted cache payloads are
owner-readable only; existing original file permissions are preserved. HTTP
downloads and ZIP expansion reserve
projected bytes and per-entry metadata/block overhead before allocation, and check available space
before each write. Participating allocations share an original file lock;
external programs writing these directories are not covered by this application
admission limit or a filesystem quota.

At capacity, new transfers stay Queued with the capacity reason and do not spend
a provider attempt. Existing unconfirmed pack captures block another download
for that DDL ID. These checks preserve Remove and NZB handoff behavior. Cache
admission never deletes retained originals or claims an import acknowledgement.
Recovery that reuses a complete extraction can continue above the budget without
allocating another copy: every ZIP member, implicit directory and comic archive
must independently match the unchanged original. Missing, changed or ambiguous
members remain available for review; separate physical sources are not merged.
An existing cache above the default budget therefore holds new allocations until
verified recovery or an explicit budget increase makes space available. This
policy covers Mylar's cache and participating normalizer `.mylar-pack-*` stages, not the normalizer's independent retained sources.

Automatic native metadata staging has a separate initial-copy guard. Before creating an attempt folder or receipt, it checks the unchanged source generation, refuses another unresolved stage for that generation, bounds one copy by the smaller of the archive 4 GiB limit and `ddl_cache_max_gib`, and requires its staging filesystem to have the copy bytes plus block/receipt overhead and `ddl_cache_min_free_gib` available. These existing scalar settings add no new root or configuration knob. The native Writer serializes cooperating automatic tagger attempts. This is admission for one copy and a sampled free-space floor, not an aggregate quota for `modern-tagger-v2`, retained history or Publisher workspaces. The Publisher's existing workspace free-space check remains. Retained stages are neither deleted nor automatically reused; an unresolved publication intent still holds ordinary admission. Metadata lookup failures before staging create no full archive copy.

The authenticated `getHealth` reply exposes a typed effective cache policy only under admitted native Writer exclusion. It includes original config/lock/root identities and the actual effective limits; it does not expose config values other than those limits. Admitted normal startup initializes the shared reservation lock. Health reads never create it. A matching worker uses the prefetched policy and existing physical mount aliases under its Writer, opens the original lock through the read-only config bind, and refuses absent, stale or unmapped policy. Old images without this policy cannot authorize new worker pack staging. Conversion is finalized in independent state before exact output bytes are reserved and copied; failed partials remain retained, and the cache lock is released before import dispatch. Positive growth above the maximum still holds; this is not an automatic budget increase.

The effective policy separately binds the actual DDL directory even when it is a subtree of the aggregate CACHE_DIR. The worker checks the declared writable DDL alias against that exact original subtree and retains the aggregate roots for accounting; it never adds the writable alias as a duplicate budget root or permits growth in another aggregate root. Native config observation accepts the owning regular-file contract (root/current owner, no group/world write, at most 2 MiB), preserving its original mode and hash.

Each unchanged pack member/source generation has one exclusive conversion workspace. A durable finalized receipt binds the original source path/full identity/hash, workspace identity and finalized output full identity/hash. Capacity refusal retains it; a later cycle verifies the same originals and preservation before reusing it without conversion duplication. Incomplete, changed or unknown attempts remain for owning review. Minimum positive cache admission precedes a new workspace, and exact finalized-size admission still precedes cache copy. No source cleanup, budget increase or ACK follows from this receipt.

The published image includes patches from `config/` to handle missing DDL
download sizes without breaking the queue page and to reject HTTP errors or
HTML responses before saving them as comic archives. The build-time patching is idempotent and
marks downloads Failed when their mirrors are exhausted. The build checks the expected
upstream source before patching. When changing the pinned base, verify the patches
against its source; remove them once upstream handles these cases. It does
not increase Mylar's single DDL worker or post-processing concurrency.
The tagger-timeout adapter bounds ComicTagger runs to 180 seconds and retains the
original on timeout. Network failures while finding another DDL mirror are
retried three times without terminating the queue thread. The unnumbered-issue adapter
preserves Mylar's native issue-1 fallback for unnumbered one-shots. Resume
requests append only when the saved file matches the requested offset and the
server returns HTTP 206 with that starting offset;
a server that ignores Range restarts the partial file instead of corrupting it by
appending a full response. Requeued transfers are marked Queued so an interrupted
item cannot obscure the active download's progress. The queue table refreshes
with the active-download poll and shows measured percentages, `0%` for queued
items, `100%` for completed items, and `Unknown` when the provider supplies no
total size. Failed items show `--`. Percentage sorting is numeric, and polling
preserves the current page and scroll position.
Queue and history labels use the saved release title, matching the active download
even when a pack is linked to one issue or its legacy pack flag is missing. Entries
without a release title retain their catalog label. This does not change issue
links, pack membership, or import status.

Unknown DDL mirror types fail the current attempt without reusing another
transfer's result. Manual Resume prefers the staged `.part` file and starts a
fresh request when no saved bytes exist.

Failed GetComics downloads immediately check alternative mirrors and give the
replacement priority over normal pack/single and age preferences. Main and Mirror
remain distinct providers. Failed-provider history and the six-attempt budget
survive mirror changes and restarts. Explicit manual restart resets the budget
and failure history. Priority does not bypass pause, cooldown or intake limits.
Mirror selection follows the configured provider order using only available,
eligible links. Missing Main or Mirror links do not terminate the DDL worker;
selection continues with the next available preferred provider. SD/Digital and
HD variants retain the configured upscaled preference, with an available variant
used when the preferred variant is absent. With multiple eligible links, no
matching preference returns a normal lookup failure without writing a replacement
queue entry. A lone eligible link keeps the native direct-selection behavior.

When every queued provider is cooling down, Mylar checks releases in the configured
queue order for a non-cooling mirror. It checks at most one release every five
seconds and waits five minutes before rechecking an unchanged release. Misses keep
the original queued mirror and spend no transfer attempts. Available replacements
update the existing pending entry and its displayed execution order. Activity shows
lookup outcomes. Concurrent removal, changed release identity or NZB handoff takes
precedence over a lookup result. A replacement that changes a pack into multiple
child downloads requires review instead of duplicating its original queue entry.

The adapters are organized by responsibility rather than delivery batch. See the
[module map](config/MODULES.md) for their source ownership, dependency order, and
focused tests. `config/apply_patches.py` owns the ordered adapter list used by both
the image build and isolated verification.

The image also rolls back failed SQLite writes before retrying, preserves explicit
catalog volume 1, and keeps years that are part of a series title during filename
matching. Recovery for an unnumbered collected edition requires one actual catalog
issue, an exact title or ordinary alias, and one main comic file. Conflicting
issue numbers, annual aliases, variants, and supplemental annotations are not
collapsed into that issue.
Native rescans also hold a Deluxe Edition, collected-edition, omnibus or hardcover
suffix against a regular-issue catalog, even when stale embedded metadata points
to that issue. Edition words in the actual catalog title remain valid.

Annual filenames such as `Action.Comics.2021.Annual.001.(2021).cbz` can match
the base series when the explicit annual qualifier agrees with the parsed year.
The initial catalog lookup and filename comparison use the same rule. Literal
years in registered titles and separate annual-series owners remain distinct;
issue, release-date, volume and annual ownership checks still decide import.
Missing or conflicting year evidence cannot create a new base-series match.

Story-arc searches queue every eligible missing entry with its arc identity and
preserve already imported issues and annuals. TalkHard pull-list navigation uses
Wednesday release weeks across year boundaries, including valid week 53. Legacy
and file-pull modes retain their existing stored week identities. Successful provider refreshes persist the current
poll timestamp independently of the requested release week.
When a weekly entry conflicts with the catalog release date, it remains held for
release review. That conflict preserves the issue's existing Wanted or other
catalog status. The weekly page labels it “Release needs review”; check the
publisher's on-sale date and the issue identity before changing the series link.

The image adds authenticated `getHealth` and `reportFailedDownload` API
commands. Both require the primary API key. Keep Mylar's API enabled. The Docker
probe checks enabled workers every 60 seconds and reports a failure when a worker
is down or an active download/post-processing backlog makes no progress for 15 minutes.
When every pending DDL provider is cooling and no transfer is active, health reports
the expected retry time instead. It allows two minutes after cooldown expiry for
work to resume, but one continuous hour without useful progress still alerts,
even if cooldowns keep extending. Invalid cooldown state also fails visibly.
New queue arrivals do not reset that timer. Idle queues are healthy. Docker marks
the container unhealthy after three failed probes. With valid in-process
post-processing telemetry, retained completed files are reported as unresolved
intake rather than queued work. Real queued or active imports still require useful
progress, and a manual scan fails health after 15 minutes in the same invocation.
Repeated scans do not count as import progress. Missing or invalid telemetry keeps
the conservative backlog classification.

Background Wanted searches enter native admission before checking workflow
reservations and dispatching downloads. Provider requests and rate-limit waits
run outside Writer; their observation updates take separate admitted windows.
DDL selection, intake admission and priority
consumption share the same Writer window. Refused work stays queued; no recovery
marker is cleared to force progress. Archive transfers run outside that selection
window. Retry, cooldown and completion state use separate admitted windows.
Completion waits for admission without repeating the download; a mutation or
exit failure is never replayed. Streaming progress samples skip busy Writer
windows and pending worker turns, while actual completion still requires full
native admission.
Search maintenance observes sixteen existing library entries per tick in rotating
order, so status polling does not rescan the entire NFS library under Writer.
These rolling observations grant no import acknowledgement or publication rights;
full presence checks remain available to their existing callers.
Scheduled Wanted scans wait for an active individual search and then enqueue
eligible issues under admission, rather than losing the scheduled pass until
the next interval. They preserve the active search lock and provider pacing.
NZB monitoring records queue ownership and completion under admission while
downloader polling runs outside Writer, so waiting for a download cannot block
other native work.

Matching workers may opt into a bounded deterministic turn through the existing
`media-writer` mount; see [worker scheduling](../komga/README.md#restricted-recurring-pack-recovery).
Native background operations yield at their next safe admission boundary while
the original request is valid. Already admitted work finishes. Primary-key APIs
retain scheduling access and perform all existing publication checks. Admitted
health advertises `workflow.worker_turn: 1`. The request is scheduling state,
grants no publication rights, expires within five minutes on the same boot, and
is not a recovery marker. Unknown or expired requests grant no priority.

After admitted startup, a transient publication `held` / `writer-busy` sample can
report current worker liveness without opening the catalog, workflow Store or
cache policy. Health allows at most 15 continuous minutes of contention when all
enabled workers are alive and no known pending marker or overdue progress is
present. Repeated busy samples preserve the original grace deadline and prior
progress observations. Missing, stale or malformed telemetry, incomplete startup,
persistent holds and dead enabled workers fail health. A fresh admitted full
snapshot resets only the contention clock; existing progress/cooldown checks
continue. Busy telemetry retains the held state and unavailable census, and
supplies no publication admission. Health uses an existing zero-wait Writer
before the full admitted snapshot so a concurrent writer cannot turn the status
probe into a long operation wait.

Primary-key `getHealth` callers may explicitly pass `writer_wait` in seconds
between zero and 120 for a coordinated readiness observation. This acquires the
existing Writer once and recomputes authority and the complete census under that
hold. The waiting process/config probe caps it by its original remaining observation
budget. Ordinary monitoring omits the parameter, and observations made while an
owning recovery lease is held remain zero-wait. A timeout still returns a held
sample with no census; neither waiting nor a ready reply transfers Writer
ownership or authorizes a later operation.

For an initialized workflow store, health computes fresh intake status without
saving an intake record or emitting an intake-transition event. Ordinary intake
persists initialization and decision transitions, including a transition first
observed by health. Unchanged decisions return current queue/storage samples
without rewriting the durable record; pause/resume hysteresis survives restarts. Reading an already private workflow database preserves its permissions
and modification/change timestamps; normal store access still corrects a nonprivate mode to `0600`.
This does not change the existing startup initialization of a missing store.

For slow authenticated pages or queue preferences, distinguish a prompt
`writer-busy` health response from time spent inside the admitted request.
[`publication_http` and `operation`](config/native_writers.py) check current
authority around the handler while holding Writer. Trace the active thread and
its database reads before changing queue concurrency or extending timeouts.
[`initialization_witness`](config/publication_guard.py) validates every committed
receipt, then resolves each unique physical database/Writer identity pair once
within that invocation. The final marker projection remains independent. Grouped
projection results are discarded when the call returns and are never cached
across requests.
Within one registry read, identical archive inventories also reuse successful
pure content validation, bounded to 32 inventories and 8 MiB. The memo is local
to the calling thread and is discarded on return or error. Changed inventory
bytes are validated again; database, ledger, identity and filesystem checks still
run in full. This adds no admission rights or configuration settings.
Within each historical identity projection, ledger prefixes compare against one
fully validated transaction capture. An independent final capture still detects
authority changes after callbacks, alongside pending, input and filesystem
closure. The public prefix reader continues taking a fresh capture on every call.
No projection or authority result survives the invocation.
[The scaling regressions](config/test_identity_admission_scaling.py) check both
repeated witnesses and a newly distinct binding, and require the next read to
refuse malformed ledger history.

In Uptime Kuma, add a **Docker Container** monitor for `mylar3` using the existing
read-only Docker host, under **Critical Containers**, and attach your notification
routes. Keep the HTTPS monitor for web access. Worker failures then appear in
Kuma's dashboard and Docker's health state without publishing the health API.

Enable **Failed Download Handling** and **Automatically Retry Failed Downloads**
in Mylar. The optional Komga maintenance worker uses native failed-release handling
only when one download record maps unambiguously to an issue. See
[completed-download maintenance](../komga/README.md#completed-download-maintenance).

Before changing the image, pull the candidate explicitly, then run:

```bash
./verify-image.sh IMAGE_REFERENCE
```

Run the gate from this full Git checkout with host Python 3 available. Its
repository helper inventories only tracked public configuration files; ignored
live configuration and caches are excluded. The source mounts remain read-only,
and fault tests change disposable copies owned by the fixture user. The gate limits
memory to 512 MiB. Both disposable scratch filesystems, `/tmp` and the private
authenticated fixture HOME, have a 2 GiB ceiling. Each needs room for the app-only
Restic transport's unchanged 1 GiB preservation reserve, bounded index and private
fixtures. The authenticated tests keep their synthetic repository under HOME.
The image-build remaining-controls stage uses the same ceilings. These test
settings do not change live service resources or backup policy.

The gate copies public application source inside an isolated container, applies
all build-time patches, and runs DDL, tagging-timeout, and health regressions. It has
no network or live configuration mounts. Repository CI installs the current public
patches in a disposable layer over the pinned upstream image before running this
gate, so fresh interpreter checks exercise the actual application module paths.
The full custom-image build also runs the gate with its installed dependencies.
The isolated DDL transport uses the bundled CPython 3.13, as required by
pycparser 3.12; the Mylar daemon retains its base-image CPython 3.10.
A source mismatch fails the gate and requires patch review.
Independent owning suites use at most four subprocesses, each with its own
source and fixture roots. The longest publication/tagging suite starts first;
per-suite elapsed times are logged, and every result must pass before later gates.

The custom-image build splits verification into two parallel BuildKit branches
from the same pinned archive SDK and Modern tagger runtime. One branch runs all
117 publication/tagging tests with zero skips against an explicit, hash-checked
source manifest. The other runs the remaining checks with at most three owning
suite children. The final aggregate stage requires both branches and verifies
the tagging result against the current source files before producing the image.
An unrelated source edit can therefore reuse the tagging layer; changing any of
its declared inputs or common runtime invalidates it. Repository checks verify
the manifest's dependency closure and generated Docker copy list. The standalone
`verify_image.py` command still runs the complete gate by default. These build
results provide no cached live ownership, import or acknowledgement authority.

The full custom-image gate also runs [installed ordinary-pipeline checks](config/ordinary_pipeline/README.md)
for discovery, first import, a reply lost after durable completion, and import
followed by rename and preserved metadata. Each uses new disposable state and
real installed processing, catalog and acknowledgement functions. The lightweight
upstream lane explicitly reports that it supplies no ordinary-pipeline runtime
proof. Metadata rewriting preserves existing ZIP entry order, including the
position of root `ComicInfo.xml`; it requires no preferred metadata position.
After deployment, also check `/check_ActiveDDL`, queue progress, and library data
preservation. The offline gate cannot verify a download provider's availability.

## Queue control and import problems

The image adapts GetComics parsing to supported BeautifulSoup method names and
string filters, and closes cached HTML files after parsing, including on parser
failure. Build checks exercise the cached parser with deprecation warnings
treated as errors. These compatibility fixes preserve mirror selection and
catalog/queue behavior.

The image includes queue control. The queue table
uses download-status badges instead of full-row status colors. Completed transfers
are labeled **Downloaded**, with a **Review import** link to post-processing.
Failed downloads link to Import problems and NZB handoffs link to Activity.
**Show transfer details** reveals received bytes, speed and time since progress.
Routine refreshes use an indicator above the table and preserve the current page.
The table
shows received bytes, recent speed, seconds since progress, attempts, and cooldown
status. Completed individual issues show **Post-processed; ordinary import acknowledged**
only after the native importer records a durable acknowledgement for that exact
DDL delivery and its current owner, payload and destination. A Downloaded record
or an existing library file alone leaves import unconfirmed. The **Download / import status** column keeps completed items clear of retry
notation. Their download attempt count remains available in a tooltip, with no
provider cooldown.
Queued labels follow the current pause setting and provider cooldown deadline,
so an expired cooldown does not remain displayed from an earlier blocked attempt.
The tooltip separates download attempts used from the retry limit; the limit is
not a mirror count. No attempt fraction appears in the status label.
Awaiting post-processing is shown only for a matching entry actually in the
post-processing queue. Active runs and finished runs have distinct labels; other
completed downloads show that their import is unconfirmed instead of claiming
they are queued. If the shared media writer remains busy for the 180-second admission
timeout, the untouched processing job returns to the queue with its original issue
and DDL identity. The serial worker retries it after other queued work. Invalid
writer state and failures after processing starts still require review. Ordinary
HTTP and API requests also wait for a transient Writer-busy probe, then recheck
publication authority under the acquired Writer. A busy probe alone does not require
startup review or restart. The health probe requests up to ten seconds of Writer
wait within its existing twenty-second container deadline, so recurring passes do
not keep every full observation at the same busy boundary. Recovery fences refuse
immediately rather than consuming the contention retry window. Durable holds and incomplete startup still refuse entry;
self-admitted recovery APIs retain their separate admission rules. Existing
downloads stranded by an older image need a verified resubmission of the retained
archive. Pack downloads are not marked imported based on one member issue. Explicit
integer issue lists and ranges show how many members have a Downloaded or Archived
record and a nonempty library file. Missing files and ambiguous membership prevent
a fully imported label. Presence counts remain separate from exact member delivery
acknowledgements. Pack confirmation and source cleanup require each comic member
to retain its original ordinary import token. Without a verified member inventory,
unspecified annuals, collected editions, and
unknown member lists remain unconfirmed. Within one run, Mylar processes each
successfully completed comic/source pair once, including when acquisition and
manual discovery find the same file. Finished processing runs also use the existing retained
Activity journal, and new runs retain their exact DDL ID and processing receipt.
A restart or newer processing activity does not turn a finished pack back into a
waiting item, even when extraction changes its folder name. The health probe counts new byte high-water marks and completed downloads.
Switching mirrors or shrinking the queue alone cannot clear a stall warning.

Active DDL progress and stall tracking resolve provider temporary filenames against
the download directory, including Pixel basenames and staged `.part` files. A brief
absence during setup or handoff is shown as waiting for file activity; it does not
imply that the download needs restarting. Retry diagnostics still track stalled
transfers independently.

DDL Queue Management keeps the active transfer visible when its size is unknown,
with an indeterminate progress bar. Failed refreshes retain the last snapshot and
disable active-download actions until fresh status arrives. Requests do not overlap,
and polling pauses in hidden tabs. Queue-preference reads retry transient failures
up to three times with bounded delays. **Refresh status** starts another read after
retries are exhausted or sign-in is restored. Reconnecting preserves unsaved choices;
failed mutations are never retried automatically. Hidden or departing pages cancel
preference reads and timers. The queue becomes labeled cards on small screens,
with a sort selector, while larger screens retain the full table. Queue-wide actions
are separate from active-download controls. Removing an entry uses an inline
Remove / Cancel confirmation in its row; Escape cancels. Aborting a download or
clearing the queue still asks for confirmation. Workflow pages use compact charcoal
buttons with white labels, with larger touch targets on touch devices.

Each release gets up to six attempts across restarts and mirror changes, and can
stop earlier when its available mirrors fail. Confirmed mirror exhaustion shows
how many distinct mirrors failed. Eligible single issues then get one NZB-only
fallback search, as described under Activity below. Mirror lookup
failures, changed pack layouts and the retry limit have separate explanations.
Older failed records without a terminal receipt show the known failed-mirror count
without claiming a total. Restart and Resume clear the terminal receipt. A provider cooldown appears as a retry countdown only for
queued entries with downloads enabled and attempts remaining. Two consecutive
failures on a provider cause a 15-minute cooldown for that provider. HTTP 429 starts
the cooldown immediately. Other eligible providers continue. An explicit Restart
or Resume resets that release's attempt budget, while the provider cooldown remains.
Review the reason before restarting exhausted releases.

When every previously observed GetComics download host is still cooling down,
new searches temporarily try enabled, unblocked NZB indexers first. Their relative
order is preserved, and DDL remains a fallback if NZB searches find nothing.
Existing queued downloads are not re-snatched or removed. The next search after
any host's cooldown expires uses the saved provider order again, without a restart
or configuration write. An enabled independent external DDL server or AirDC++
source retains the normal order because GetComics cooldowns do not cover it.
Missing or unreadable cooldown data also leaves the normal order unchanged.

At worker startup, persisted Queued and Downloading records are reconciled with
items already in memory. Interrupted records become Queued and are added once.
Eligible main-server partials resume when automatic DDL resume is enabled. Completed
records are not re-downloaded. Keep **DDL Auto Resume** enabled to preserve transfer
progress across planned restarts.

Main-server HTTP transfers use `.part` files. Size headers, resume offsets, and
archive integrity must pass before promotion. Validation runs in a child process
with a 180-second limit. ZIP packs are validated before extraction and their comic
archives are validated before the complete folder is published. RAR and 7z validation
require the decoder tools in the candidate image. Unsupported or failed validation
retains the source. Conflicting partials receive `.retained-<timestamp>` suffixes,
and unsuccessful pack extraction remains in `.mylar-unpack-*` directories. These
recovery files have no automatic expiry and should be reviewed before removal.

Use **Import problems** from the main **Manage** page or DDL Queue Management to see stable unmatched downloads,
validation failures, quarantine/replacement status, releases that exhausted their
attempts, and issues left Snatched for over 24 hours. The optional Komga maintenance
worker publishes file reports through the primary-key `reportImportProblems` API.
Missing or stale reports are labeled. Recovery states use readable labels and can
be filtered alongside problem types. The report overview separates item counts,
recorded replacements, and freshness. Narrow screens show labeled item cards.
**Refresh report** reloads the latest saved report without starting a
new scan or replacement search. Each row links to its next review screen:
processing, conversion, replacement queue or import matches. **View issue activity**
opens history filtered to that issue. Replaced downloads show their library outcome
even when the saved recovery phase still says a search was queued. Stale reports
show a worker-check warning above the table. Ambiguous imports with candidate proposals link
to Activity for explicit issue selection; viewing the report never assigns an
issue or deletes files. It uses the existing Mylar login and ingress.

`ddl-control.json`, `import-problems.json` and the private
`ordinary-import-v1.sqlite` live in Mylar's existing data directory. The separate
import history retains one-use attempts and acknowledgements without changing
the workflow journal. Unknown or interrupted evidence remains held; lost responses
use passive verification rather than resubmission.
Back them up with the application database and configuration. Invalid control state
fails visibly instead of silently resetting attempt budgets. No new public port,
Docker access, credentials, or media mount is required.

## Media preparation prerequisite

Verify the configured media directories exist on the intended filesystem before
running preparation. The helper refuses to create missing media paths. Directory
existence alone does not verify the remote mount; check its source and access.

## Library and Wanted review

Library separates publication status from monitoring status and labels monitoring
states in text. Wanted uses status badges, labeled filters, and section links to
upcoming and availability lists. Its bulk status selector requires Apply instead
of changing issues immediately. Selection applies to the current server-side
page. Marking Downloaded or Archived changes status, not library file contents.
Both pages keep native sorting, filters and data loading, with labeled rows on
narrow screens.

## History review

History uses readable status badges and links each catalog issue to its Activity
history. Snatched records a download request; Post-Processed records a processing
step. Neither label alone proves a verified import. Selection controls count unique
issues on the current page. Bulk actions require Apply and confirmation, and native
Clear also resets issue status. Clearing affects all history entries for a selected
issue. Separate History maintenance controls retain the native clearing routes,
including the download log, with explicit confirmation. Table redraws preserve
scroll position and narrow layouts show labeled rows. These changes do not alter
history storage or native retry behavior.

## Post-processing monitor

Open **Post-processing** from Manage, DDL Queue Management, or Import problems.
The authenticated page at `postProcessing` shows worker availability, processing
lock state, active runs and elapsed time, the first 100 waiting items, up to 50
recent run observations, and recent confirmed imports. The monitor does not consume
queue entries, change concurrency, or offer destructive queue controls. A finished
run is separate from an import confirmed by Mylar history and a Downloaded issue.

The page separates active work, waiting items, run history, conversion, tagging,
library maintenance and confirmed imports into review sections. Each links to its
related settings or troubleshooting screen. Worker availability warnings include
a next step. Empty tables hide search and pagination controls, and unchanged
refresh data preserves table views.

Status refreshes every five seconds without overlapping requests. Failed refreshes
retain the last snapshot with a stale warning. Mylar does not provide a reliable
post-processing percentage. Active and recent run/tagging observations are held in
memory and reset on restart.

The archive table shows original and output formats, conversion outcomes, and
metadata changes observed around Mylar's tagger. ZIP metadata comparisons read
bounded ComicInfo.xml and ComicBookInfo blocks. They establish added, updated,
unchanged, or removed metadata, not whether individual field values are correct.
Uninspected original metadata is labeled explicitly. Library normalization reports
preservation, since it converts archives without retagging them.

The optional Komga maintenance worker includes a bounded conversion summary in its
existing primary-key `reportImportProblems` call. Mylar stores it privately as
`archive-processing.json` alongside its other reports. Missing or stale reports are
labeled. Deploy the updated Mylar image before restarting the maintenance worker.
No new ports, credentials, environment values, or mounts are required.


## Shared interface components

The base template initializes native jQuery UI buttons across Mylar, including
controls added by live status refreshes. Existing icons and click handlers remain
owned by Mylar. A shared component stylesheet owns control height, corner radius,
spacing and keyboard focus. The selected interface controls colors and icons. Carbon uses one shared charcoal
palette; the default interface keeps its native theme colors.
Disabled attributes stay synchronized with the widget state. Header search,
notification actions, scheduler and StoryArc actions, weekly-pull controls and
dialog buttons use the same integration. Existing widgets initialized after
insertion are adopted without replacing their handlers or icons. Password and
email fields share form geometry; native checkboxes and radio buttons keep their
behavior. Dialog close controls retain their native lifecycle and keyboard support. DataTables
pagination shares control sizing and Carbon colors while retaining its native
current/disabled states and navigation handlers. Review navigation
uses the same button presentation while retaining link semantics. Activity, Import
problems, Post-processing, Library, Wanted, History and Manage share this integration.
Manage keeps its four native tabs with labeled scan and processing forms, separate
save-only and scan actions, import-status guidance, grouped export tools, and
responsive scheduler and queue tables. A scan flag is submitted only by the scan
action; the explicit running-import override belongs to that form. Repeated panel
refreshes retain one status poller and one manual-processing handler. Scan and
processing submissions are distinguished from confirmed library imports.
Weekly releases use labeled week navigation, release and wanted counts, a named
filter, neutral rows with status badges, and visible row-action labels. Publisher
bulk-add and weekly-copy controls retain their native scope and settings. Narrow
screens keep the release table scrollable; both themes share the same geometry.
`component_examples.html` provides enabled, disabled, dynamic and navigation
examples for a preview using native theme assets, including late native widgets
and dialogs. Maintenance uses the same shared components. Login uses static
shared theme roles, visible field labels, password-manager autocomplete and
a responsive form without loading jQuery UI. The comic reader keeps its
separate native Materialize interface. The held-startup screen remains
self-contained and selects the same light or Carbon appearance without catalog
access.

## Desktop layout

The image adds a shared layout override for screens at least 1,000 pixels
wide. Header, content, footer, and library tables use the available width with
consistent outer margins. Table wrappers allow horizontal scrolling when their
contents cannot fit, and page action buttons wrap onto additional lines.

At 1,600 pixels and wider, the post-processing monitor places active and waiting
work side by side. Narrower screens retain the native compact layout. The override
preserves the selected theme and does not change queue or processing behavior.


Import problems also accepts maintenance recovery states: automatic import
submitted, submission needing review, and matched formats needing conversion.
Submission retains the source and does not establish successful library import.
Configure opt-in automatic matching recovery in the Komga maintenance worker.

Desktop navigation at 1,200 pixels and wider adds a Library link and a Queues menu
for Activity, DDL, post-processing, and import problems. The menu supports keyboard activation,
Escape to close, outside-click dismissal, and a current-page indicator. Page actions
stay near the left-aligned heading. Wide tables give names and diagnostic text more
space, and post-processing summaries use aligned cards and balanced queue panels.

## Wanted backlogs

Prowlarr download URLs share a `/download` endpoint. The image derives a private
release ID from the indexer path and encoded release link instead of treating
every result as the same download. Failed-release checks retain genuine older
failures by exact release name while allowing unrelated matches through. API
keys and download URLs are not stored in the new ID.

For a large back catalog, enable **Pack Priority** in DDL settings. GetComics
then searches the series and year first and prefers a verified pack match. The
existing pack inventory and import checks still determine which issues were
actually imported. This setting is separate from the per-series **Allow Packs**
option used by torrent searches.

Choose DDL host priority from observed download results. Prefer Main when it
works and other hosts repeatedly fail; retain alternative hosts for fallback.
Provider cooldowns and intake limits still apply. Keep the configured search
delays rather than removing pacing to compensate for a large backlog.

**Search Tier Cutoff** uses an issue's date added to Mylar, not its publication
year. Wanted entries older than that window receive RSS matching but are skipped
by the scheduled active search. A longer window, such as 90 days during backlog
recovery, keeps recently added collections eligible. **Search on startup**
repopulates the search queue after a restart. Review queue depth before repeatedly
forcing full searches, and use Activity's confirmed library imports to measure
progress. Search matches and Snatched status do not prove acquisition.

Verified failed-download recovery persists a regular issue as Wanted before
submitting its manual replacement search. The update requires the exact failed
issue/series owner and no library location; changed owners, imported files and
annual misclassification remain for review. This preserves search eligibility
if submission fails or the in-memory queue is lost on restart. Startup search,
scheduled cutoff and RSS settings still govern when the replacement is sought;
the failed release remains excluded. Native scheduled searches already include
Failed issues when both automatic failure settings are enabled; explicit Wanted
status avoids depending on that conditional fallback.

## Activity and workflow controls

Activity places issue history and import review before pack inventory and settings.
Pack search and status filters apply to the loaded inventory, with ten packs per
page. Open pack details remain open across inventory refreshes. Search and paging
do not start downloads or change pack verification. Narrow layouts label activity
and submission fields instead of requiring horizontal table scrolling.

Open **Activity** from Manage or the Queues menu. The authenticated `activity`
page combines search/provider results, download, conversion, tagging and processing
observations. History survives restarts in private `workflow.sqlite` beside Mylar's
database. It retains up to 5,000 events and 30 days, with 100 events per page and
issue/stage filters. This starts recording new observations, not a historical
backfill. Older pages pause automatic updates; failed refreshes retain the last
snapshot with a stale warning. Finished processing is separate from confirmed
library import. Library confirmation requires a nonempty file at the tracked series
location. Annual imports contribute to progress and recent-import observations;
missing files do not release download ownership.

Authenticated health responses include bounded workflow observer diagnostics for
future event-write and scheduler failures: branch counters and the last fixed
exception category and trusted workflow callsite. Exception messages, arguments
and foreign paths are excluded. The existing error counter and refusal behavior
remain unchanged; diagnostics do not reset failures or grant processing readiness.

**Try NZB instead** requests a replacement for one inactive, single-issue DDL
entry. The native serialized search uses only enabled, unblocked NZB providers
and retains native pacing and candidate validation. Packs, active or duplicate
work, and already imported issues are rejected. The original DDL entry is held
before the search; a definite no-result restores only that entry without requeueing another active DDL, while confirmed NZB acceptance
keeps it held. Partial files and retry history remain. Automatic waiting-age handoff is off by
default; enabling it starts with a two-hour waiting threshold and considers at most
one eligible issue per scheduler cycle.

**Remove** cancels a handoff that is still queued for NZB search and removes its
DDL row. A stale queued search cannot submit it afterward. If the NZB client has
already accepted the handoff, Remove clears only the DDL row; the downstream job
continues. Searching or uncertain submissions stay held for review in Activity.
Removal retains partial files, issue status and downstream download history.

Confirmed mirror exhaustion also triggers one last NZB-only search for an eligible
failed single issue, independently of the waiting-age setting. It requires an
enabled, unblocked NZB indexer and NZBGet or SABnzbd, and waits for intake capacity
and publication of the DDL failure. Packs, one-offs, imported issues and issues owned by another task
remain excluded. Cooldowns, lookup failures, changed pack layouts, the retry limit
and older failures without a matching exhaustion receipt do not trigger it.
The attempt persists per release across restarts. If no NZB is accepted, the DDL
stays Failed without restarting its mirrors. Accepted or uncertain submissions
remain held under the existing review rules. A restart during the final search
also requires review rather than replaying the search. Activity records the fallback and
its outcome. Existing failed entries with a matching receipt are also eligible.

Uncertain downloader responses remain held across restarts to prevent repeated
sends. Activity exposes both DDL handoffs and ordinary NZB submissions needing
review. Check the downloader and post-processing queues before checking the
confirmation box. Keep the hold if accepted work exists; allow retry or restore
DDL only after verifying no queued or active work remains. Do not delete journal
records to bypass a hold.

**Resolve import matches** shows candidate series, start year, issue number,
existing status, and agreeing/conflicting evidence from the optional Komga worker.
Regular issues and non-deleted annuals use the same guided admission and release
checks. Annual IDs resolve to their parent series; deleted annuals cannot fall back
to a regular-issue record with the same ID. Archived intent is preserved.
No candidate is selected automatically. Confirming a candidate submits a
source-version-bound request; a changed source requires a new review. A requested
series alias covers only the displayed exact source series/start-year pair and
activates after confirmed import. Aliases require matching issue/year evidence,
remain visible, and can be disabled. See
[guided matching](../komga/README.md#guided-matching-and-series-aliases) for worker
prerequisites and preserved-source behavior.

**Intake settings** pause new searches and snatches when processing or storage
limits are reached. Defaults enable intake control at 50 pending items, resume at
20, and use 5/8 GiB free-space pause/resume thresholds. The separate thresholds
prevent repeated pause/resume switching. Existing transfers and processing drain
normally, deferred searches stay queued, and no retry budget is consumed by a
pause. Missing or unreadable configured storage stops new intake and reports the
reason; it never creates a replacement directory. Change these settings in Activity,
not environment variables.

Activity and Post-processing have section links for reaching review controls and
conversion details directly. Activity history scrolls within a bounded region,
with a stage selector and clear-filter action. Requests show feedback beside their
controls, and unchanged import-review controls preserve keyboard focus during refresh.
Import problems can clear its recovery and text filters together. All four queue
workflow pages use native-style buttons with explicit readable colors for normal,
hover, focus, pressed, and disabled states.

Workflow uses existing configuration/state volumes, login, primary-key worker API
and ingress. Mutations require POST and a session-bound CSRF token. Back up the
whole Mylar data directory, including `workflow.sqlite` and existing control files.
Deploy the Mylar image before its matching maintenance worker image. No additional
service, port, credential, mount or concurrency is introduced.

## Rootless build verification

The owning build and image verifier run the authenticated standalone controls
against disposable fixtures. In a rootless user namespace, BuildKit can expose
its real `/dev/null` (character device 1:3) with unmapped owner 65534. The target
fixture copy permits that owner only when the UID map proves the rootless
namespace and the device actually has that unmapped owner. Initial-namespace
fixtures retain the strict root-owner guard. Type, device-number and identity
checks still run. Source drift at this fixture projection refuses verification.
The production crypto helpers and installed host authority retain their original
checks; passing this fixture does not qualify live host authority or backups.

## Image updates and rollback

`MYLAR3_IMAGE` selects the published image. Use a `sha-<full-commit>` tag or digest
from [custom image builds](../../documents/CUSTOM-IMAGES.md) for repeatable deployments.
Linux amd64 is the verified platform. Updates use the container image; Mylar's
in-application updater can overwrite these enhancements and should remain disabled.

Scope service interruptions to the update. For a Mylar-only interface change, keep
NZBGet and Komga running and stop only Mylar while backing up its configuration and
application state. Quiesce the cooperating normalizer when it shares the native
Writer/app state; preserve its image and original running state. Keep library and
download mounts unchanged and outside image-update backup, restore and verification.
Do not enumerate, scan, hash or read their contents for an image-only rollout.
Verify an isolated app-data restore before updating. Pull the selected image and
recreate only Mylar. Check database integrity, catalog/issue associations, settings,
operational state, native queue health, and the DDL and post-processing pages. If data is missing or
corrupt, stop writers and restore the verified backup and previous image. Remove
temporary update backups only after preservation checks pass; retain routine backups.

Review private backup-helper output mounts in the actual daemon and runtime.
A held host directory descriptor does not prove Docker accepts
`/proc/<pid>/fd/<n>` as a bind source. A runtime may reject that source before
Python starts. A tested normal-path bind must check the original directory's
physical identity inside the container before entering the backup owner. A
rename-and-replacement test must refuse the wrong directory before owner entry.
Retain host descriptor custody for proof reads and persist receipts through the
original directory. Test this geometry with disposable files and no application
mounts. This runtime proof does not verify a live backup or permit service resume.

When publication review holds a web request, Mylar shows a responsive status page
with recovery steps, a link to this guide, and a retry link for the current page.
It does not load the catalog or offer controls to clear the hold or restart the
service. Review and restart remain separate operator actions.

A valid publication census with `startup-restart-required` can coexist with a
catalog startup refusal. Check the native log and `mylar.db` companions as well
as `workflow.sqlite`; a retained catalog rollback journal blocks initialization
before queues start. Do not delete the journal or disable the startup check.
Quiesce Mylar and the coordinated worker under their native Writer, preserve the
database and journal together in Restic, and verify an isolated restore. Review
SQLite recovery on independent copies using the deployed engine before applying
it to the original. Compare logical records and integrity, preserve the original
database inode and publication controls, release the external guard, then start
Mylar and verify admitted health before resuming the worker.

Mylar startup checks publication authority before database maintenance and leaves
pending media recovery held for explicit authenticated review. It does not replay
interrupted publication automatically. Hold an external deployment guard only while
quiescing Mylar and verifying its backup, then release it before starting either
the updated or rollback image. Reacquire the guard after startup for preservation
checks. Waiting for healthy startup while retaining the guard blocks startup until the
writer-lock timeout, causing startup to fail.
Recovery bindings include filesystem device numbers and directory inodes. A
remount or reboot can change the device number while preserving every inode.
If publication authority or tagger recovery reports an identity mismatch, keep
media processing held until the affected writers are quiesced and their complete
state has a verified backup and isolated restore. Confirm terminal, cleaned
publication receipts and no pending writer markers. The unchanged tagger hash
must match the exact current inode set with the recorded previous device number.
Preserve retained staging files, original binding bytes and immutable history.
Do not clear markers or delete recovery directories to make startup succeed.

The [reviewed device-recovery contract](../../specs/023-verified-publication-corrections/contracts/publication-corrections.md#reviewed-device-identity-recovery)
defines an explicit accepted transition within the existing writer root. Its
private adoption ledger preserves earlier epochs, tokens and records. Future
device-number reconciliation requires the reviewed destination's stable Btrfs
filesystem and subvolume binding, with current file custody still checked.
Unsupported or incomplete evidence retains the hold. This records the operator's
current destination trust and does not infer missing historical filesystem
identifiers. Source, installed-image and live recovery acceptance are separate
requirements. Use only a verified matching image and reviewed operational inputs.
If the normalizer or an operator changed data during that interval, retain the
backup and reconcile the differences before restoring; do not overwrite valid
changes with an older snapshot. Confirm unrelated services remained healthy.

For a local build from the repository root:

```sh
docker build -t homelab-mylar3:local stacks/mylar3
```

The build runs the source compatibility gate. The final image contains patched
application files and the health probe, without patch scripts or regression tests.

Reviewed import holds can be released from Activity after checking both downloader
and processing queues. Late submissions from the released command are rejected.
A new explicit choice can then stage a fresh verified copy while retaining the old
receipt. For an already downloaded but unmatched NZB, choose **Use existing archive
for guided import** on its submission or handoff card. This does not queue another
search. A handoff's original DDL stays inactive as **Source review**.

## Verified packs and supplements

Enable **Verify pack members with the maintenance worker** in Activity only after
setting `maintenance.pack_import` and `maintenance.auto_import` to `true` in the
matching worker configuration. Mylar hands new DDL packs to that worker before
native anchor-based processing. Existing completed packs with retained sources
are also inventoried. Discovery identifies each source path and content generation,
including an extracted companion folder. Distinct deliveries sharing a DDL ID
retain separate inventories. A trusted download handoff can create a new capture
for a reused path without overwriting earlier member proofs. Recurring discovery
never adopts changed source identities or legacy captures automatically. It keeps
the old members and acknowledgements intact and records a separate source review.
This also prevents a reboot device-number change from rehashing an old capture on
every poll. Exact selected review remains available.

Each recurring poll inspects at most eight completed DDL rows and eight pending
captures, rotating through both sets. At most one unknown source can consume a
256 MiB content-read allowance per poll, including failed attempts. Reads stop at
each file's original size; growth or truncation refuses capture. Larger cold
sources require the trusted download handoff or selected review. All unresolved
sources and observed review paths stay protected from cleanup across pagination.
The trusted handoff retains its separate 32 GiB per-source limit. Keep both sides
enabled together; disabling the worker
while leaving Mylar's setting on retains new packs pending worker recovery.

Activity's **Packs and extras** section records each original format, catalog
identity, classification and outcome. It survives DDL history cleanup.
Packs without reported members expand to an inventory explanation and links to
post-processing status and pack verification settings. An empty inventory never
confirms a pack or its library imports. Submitted
imports remain pending until page bytes and non-metadata sidecars match the
library. Changed or missing library files invalidate completion. Cleaned packs
whose saved file identities become stale return to the worker for destination hash
verification, even when their sources and worker receipts are unavailable.
Unchanged content can receive a fresh receipt after a remount. Changed content or
incomplete destination proofs remain for review. DDL completion evidence
is independent of the bounded recent-history display and requires every capture
for that DDL ID to be complete. Displayed counts sum capture member references,
including repeated members from separate deliveries. Source generation checks
are bounded to 4,001 filesystem entries per source tree and 32 GiB across the
source and companion; larger or unstable sources remain for review. Deploy both
matching images before resuming pack automation. Related cover
collections, short cover-only archives, named extras and alternate scans are kept
in a sibling `Series - Extras` folder, without a regular issue identity. Legitimate
short comics are not rejected merely for having few pages. Ambiguous relationships
and conflicting print/digital evidence require review.

Native library rescans also check embedded ComicInfo before duplicate handling or
issue status updates. Contradictory filename numbers, catalog IDs or annual release
identities stop the rescan for review and preserve the files and existing records.
Repeated native issue numbering also requires review because filename years can
otherwise select a different catalog ID.
Untagged files retain legacy matching for unique series; same-title, same-year
volumes require an explicit matching version in the filename. This check cannot
establish publication identity when both the filename and metadata are wrong;
those files need their cover or publication credits checked before correction.
RAR and 7-Zip comic archives wait for verified CBZ conversion before rescan,
because their embedded metadata is not checked by this ZIP-based guard.

Missing exact catalog entries are requested through Mylar's native catalog
adapter. Existing statuses and deleted annual intent are preserved. An annual
with a verified catalog link to its parent can be added under that series;
otherwise an exact annual volume is tracked separately. Catalog uncertainty is
retained for review rather than repeatedly adding or submitting work. Temporary
read-only lookup failures allow up to five attempts with increasing delays, starting
at five minutes. A persisted write intent prevents retries from repeating an
uncertain catalog addition. Legacy uncertain receipts remain held for review. Pack number
ranges no longer mark inferred issue lists Snatched or overwrite them on failure.
Annual filename IDs and duplicate checks resolve against annual records even
when a standalone issue shares the same catalog ID. Deleted annuals and a
conflicting parent remain for review without replacing either file. Processing ownership is
released on empty input, errors and normal completion. Startup retains unfinished
series entries when they have issue or annual records, preserving catalog refresh
intent and parent relationships.

When the filename parser drops an annual release ID, rescan restores it only
from one live annual catalog link whose publication year agrees with a valid
parsed filename year and whose issue number agrees with the archive. A year
used as the annual number additionally must match that year. Unnumbered or
year-named single-issue releases require the exact catalog link, number, and
publication year before restoring their parsed number. All metadata checks
must pass before either correction is supplied to native rescan.
Unicode fraction numbers and equivalent numeric variant suffix spellings are
compared consistently. Unicode dashes are normalized only in the parser copy;
the actual release filename, edition labels, and scanner credits are preserved.

The existing `workflow.sqlite` also retains pack/member and catalog receipts.
Prior ComicInfo metadata and non-comic pack credits stay in the worker's
private recovery state. Verified pack sources can be cleaned after all members are accounted for. Back up both state locations. No additional public route,
credential, mount, port or processing concurrency is introduced. Deploy Mylar
before the updated worker, then enable the two opt-in settings after preservation
checks. Keep NZBGet and Komga running during this scoped update.

### DDL download scheduling

DDL Queue Management combines two independent preferences. **Download type** chooses
mixed singles and packs, singles before packs, packs before singles, or alternating.
**Sort by** chooses oldest queued first, newest queued first, oldest release first,
or newest release first. The selected sort applies within each type group, or to
each type's next item while alternating. Mixed applies it across all items.
Existing type preferences retain their behavior with oldest queued first.

Queued order uses persisted local arrival order. Existing entries are seeded in
their current queue order, and cooldowns and retries do not change age.
**Download next** overrides both preferences for one eligible entry, with provider
cooldowns still applying. **Pause new downloads** holds the next start without
interrupting an active download or NZB work. Preferences persist in the workflow
database and take effect at the next transfer boundary. The default remains mixed
with oldest queued first.

Release order uses the issue's store release date, falling back to its cover date.
For explicit pack issue ranges, oldest/newest use the earliest/latest known member
date. Other packs use the linked issue date when available. Unknown dates follow
known dates in both directions, with queue arrival order breaking ties. These
options do not use the series start year or change the saved queued-order options.

Use **View order → Download queue order** above the table to follow those saved
preferences. The estimate places active transfers first, then eligible queued
downloads, provider cooldowns, unscheduled entries and history. Position labels
show each queued entry's place. The view refreshes after preference or priority
changes and remains usable while paused. Changing the view never changes the
download preference.

Queue table reads time out after ten seconds and retry through normal polling,
retaining existing rows while disabling stale actions. Preference saves merge
atomically, so concurrent Activity and queue changes preserve unrelated settings.
Split-download IDs retain their exact identity in processing history and NZB
handoff requests.

Manage, Activity, Import problems and Post-processing use the same fluid frame
and wrapping toolbars as the DDL queue. Library and Queues navigation remains
available on smaller screens. Manage's scan form and status panel stack without
overlap; wide report tables scroll inside focusable, labeled regions. Compact
gray controls retain their existing appearance.

## Modern tagger migration

The [migration plan](../../specs/011-mylar-modern-tagger/plan.md) covers a pinned
modern ComicTagger runtime, metadata preservation, failure recovery, and an optional
DDL discovery transport. The current maintenance source builds ComicTagger
**1.6.0b11.dev0** with normal-GIL **CPython 3.13.16** under `/opt/tagger-python`
and **Pillow 13.0.0** in the isolated `/opt/comictagger` venv. Mylar and its vendored
Legacy 1.3.5 tagger retain Python 3.10. Source and host checks have passed; actual
candidate-image ABI/ICU checks, normal CI/publication and a live canary remain
pending. This describes the source candidate, not an update to the live image.
Settings → Quality & Post Processing → Metadata Tagging includes a
**ComicTagger backend** selector. **Legacy (default)** remains available during the
migration. **Modern (experimental)** is available as an explicit opt-in after
native writer coordination, live canary, crash recovery and rollback acceptance.
Select it and save settings to test it, or select Legacy and save to switch back.
Modern supports CBZ ComicRack metadata. ComicBookLover writes, conversion-only
tagging and link-based automatic placement report unsupported without changing
preferences or falling back. Let the normalizer own format conversions.
The server rejects invalid selections before changing settings. Backend changes apply
to the next tagging job, never to a job already running. Editing the configuration
to select an unavailable backend reports unsupported tagging instead of silently
using Legacy.

The image build tests the real modern CLI offline with generated CBZs, including
annual/variant metadata, Unicode, volume 1, archive comments and unrelated members.
The modern CLI clears inherited Python configuration and disables user-site imports
so Mylar's vendored legacy modules cannot shadow its pinned dependencies.
The CLI protocol helper reports only a staged save; it does not claim a verified
library import. Earlier published images passed publication, startup recovery,
native ownership and live rollback [acceptance checks](../../specs/011-mylar-modern-tagger/validation.md).
Those results do not establish acceptance of the runtime maintenance candidate.
Native manual tagging now recognizes an explicit verified in-place result and skips
its legacy temporary-file copy/delete branch. Automatic imports reject non-string
results before placement. The monitor accepts verified added/updated/unchanged and
specific failure outcomes. These guards preserve legacy paths and do not select the
modern backend. The choice persists as `Metatagging.tagger_backend` in the existing
config volume. No environment variable, mount or ingress change is required.
The native-package service provides bounded ComicVine
lookup, automatic staging and recovery admission before each job. Native routing uses
the v2 journal; annuals resolve their release volume rather than parent-series metadata.
Requests remains the archive transfer transport. Discovery has a separate opt-in described below.

The archive helper reconciles ComicInfo into a new CBZ and reopens it to check page
and sidecar hashes, comments, permissions and the exact XML. Existing notes, unknown
fields and page bookmarks survive unless explicitly replaced. Unchanged metadata
produces no output. When the CLI output already matches the approved metadata and
preserves every original ZIP member attribute, reconciliation copies that verified
archive instead of decompressing and recompressing its pages. Overrides or changed
attributes use the full rebuild. Both paths retain content checks, source-race
detection, durable staging and publication recovery. ComicVine pacing is unchanged.
Verification rejects ambiguous metadata/member names, corrupt
entries and changed sources. Current Modern limits are 4 GiB per archive and
in total unpacked data, 512 MiB per non-metadata member, 4,096 members, an 8 MiB
central directory and 256 KiB ComicInfo. ZIP64 and split archives are unsupported.
These limits apply only to Modern; Legacy retains its existing behavior.

The standalone v1 compatibility publisher uses a private versioned journal and same-filesystem staging.
It verifies page bytes before atomic Linux file exchange, then verifies the displaced
source before recording a commit. Restart recovery never blindly repeats a CLI run
or file exchange. Conflicts retain the original copy and displaced file for review.
Operation tokens and source paths have separate locks; old completed receipts do not
block newer jobs. Hardlinked files, extended attributes/ACLs and filesystems without
atomic exchange are unsupported. Native Modern jobs instead select the verified v2 NFS publisher described below.
Unfinished commit cleanup rechecks source identity/permissions and displaced contents;
unknown or malformed receipts are retained without interpreting them as failed jobs.
The startup recovery API streams pending results, skips cleaned history without
rehashing comics, and reports active locks as busy. Its caller must finish the scan
and keep modern admission closed on conflicts, invalid receipts, I/O errors or busy
jobs. Publication-mode startup retains these pending jobs for explicit reviewed
recovery before media admission, including when the selected backend is Legacy.
Core helpers ship under `/opt/mylar3-fixes` and in Mylar's package. The lookup and
service modules ship only in Mylar's package. Reviewed recovery must finish before
scans for either backend. Upgrading retains existing settings and defaults to Legacy.

Runtime and Python build dependencies have exact versions and SHA-256 locks. Build
tools stay outside the final image. Modern's interpreter is compiled from the
authenticated official source in the same pinned Jammy base; the build does not
replace the daemon interpreter or global PATH. ICU 70 comes from that base.
Explicit SSL, FFI and SQLite runtime library pins can update shared daemon
libraries, so retaining Python 3.10 does not mean every daemon dependency is
unchanged. Package license files and selected corresponding source archives are
retained under `/opt/comictagger`; CPython licenses remain under
`/opt/tagger-python`. The build rejects version/hash drift in those sources. See
[tagger-NOTICES.md](tagger-NOTICES.md). Dependabot is configured for the runtime and
build requirements files. The first bot run could not fetch referenced `.lock` files,
so hashes now live directly in `requirements.txt` and `requirements-build.txt`.
GitHub's dependency graph has successfully evaluated both corrected files. A
subsequent version-update job remains to be observed.
Review native build-package pins monthly and whenever changing the base digest.

The published image is currently built/tested for linux/amd64. A Python wheel's
arm64 availability alone is not proof of an arm64 build. No services need restarting
solely to inspect the bundled runtime.

The service preserves the automatic download source and returns a verified
disposable CBZ for native placement. Manual jobs return an in-place receipt. Existing
ComicInfo with overwrite disabled skips lookup and tagging entirely. ComicVine
lookup uses private temporary credential files, a 45-second process deadline,
bounded responses and validated issue/volume identities. Redirects and retries are
disabled. Each provider request waits the configured 2–10 second interval.
ComicVine creator credits without an assigned role do not block tagging. Modern
uses credits with recognized roles and leaves unassigned creators unmapped.
Consecutive issues can reuse validated series metadata for up to five minutes;
each issue is still fetched and checked against its expected volume. The process-local
cache holds at most 64 volumes of 16 KiB each, separates provider/credential/TLS
contexts, never extends expiry on a hit, and clears on restart. It stores no issue
responses or failed lookups. For example, two issues from the same series need three
requests instead of four while the volume entry is fresh.
Preserving existing ComicInfo completes the publication receipt without copying an
archive into its workspace or reserving space for three archive copies. Full source
integrity, identity, attribute, durable receipt and handoff checks still run. This
does not remove the disposable destination needed for automatic import placement.
Conflicting recovery receipts block new work. Private staging receipts track automatic
outputs through native placement. Cleanup removes a disposable output only when its
recorded content matches and its unchanged original still exists; uncertain or sole
remaining copies stay private for review. This does not claim a successful import.
Manual in-place publication preserves supported ACLs and user attributes exactly.
Automatic imports retain the existing native destination permission policy: cache
copies preserve file bytes and mode, without transplanting download ACLs or xattrs.
Automatic link-based placement reports unsupported tagging and keeps the original
import path; a library softlink must never reference disposable staging.

Mylar initializes private `media-writer` protocol state beside `config.ini`. Its
post-processing owner and complete manual-tagging calls hold the shared writer
lock through publication and cleanup. The normalizer can opt into the matching
[coordination override](../komga/README.md#coordination-with-mylar). Pending worker
recovery prevents admission, including after a worker crash. Include this state
in application backups and never replace it while either writer can run. Library
files are not copied for this configuration change. Renames, moves, deletion (including
the API), series imports and rescans also take this lock. The separate durable tagger
fence blocks the normalizer after a Mylar crash until publication recovery succeeds.
Recovery directories are identity-bound; missing or replaced state fails closed.

Deploy matching Mylar and normalizer images together while idle when coordination is
enabled. The normalizer durably defers Mylar rescan notifications until after releasing
its lock. An older worker can otherwise deadlock with guarded rescans, and does not
honor the new tagger fence. Do not roll back to an older image with pending publication
receipts: recover with the matching image first, or restore the verified pre-change
application state and affected canary files while writers are stopped. Live rollout,
canary and old-image rollback checks passed before exposing Modern as an opt-in.


The native NFS publisher uses separate version-2 receipts, retaining
the original inode before publishing through a no-clobber link. It preserves and
reads back supported ACLs and user attributes; it never silently substitutes for
atomic exchange. Its source filename can be temporarily absent until recovery, so
startup/scanner coordination is mandatory and old-image rollback checks must pass
before selection. Older readers reject its receipts without modifying them. No new
mount, port or privilege is required. Keep the matching normalizer coordination
enabled when both applications can write the library.

### Optional DDL discovery transport

Settings → Download settings → DDL providers includes **DDL discovery transport**.
Requests remains the default. **Curl (experimental)** uses the pinned curl_cffi
0.16.3 runtime under `/opt/ddl-transport` for provider pages and cookie discovery.
Archive transfers always retain Requests, including resume validation, retries,
provider cooldowns, NZB fallback and queue ordering. Changing the preference takes
effect at the next outer discovery operation. An active operation keeps its owner.
Select Requests and save to revert without restarting Mylar.

Curl discovery runs in isolated child processes, with an 8 MiB response limit,
a 1 MiB request-body limit, no transport retries and a bounded request deadline.
Scoped cookies, explicit proxies and TLS verification pass through the adapter.
Unsupported or unavailable choices fail explicitly without silently switching.
The dependency lock is `requirements-ddl.txt`. Installed license notices remain in
the isolated environment. See [ddl-NOTICES.md](ddl-NOTICES.md).
No additional port, mount, privilege or preparation step is required. The preference
persists as `DDL.ddl_discovery_backend` in the existing config volume.

Full curl archive streaming is deliberately unavailable. The pinned package's
streaming queue is unbounded under a slow consumer, so it fails the required
backpressure gate. The bounded local evaluator is `config/evaluate_ddl_streaming.py`.
It does not establish multi-gigabyte, stalled-server or restart/resume acceptance.

### Recovery durability limits

Publication flushes candidate data and attributes, its workspace, and the local
intent journal before displacing a source. It flushes each rename/link boundary
and records a durable terminal result before deleting retained copies. Startup
reconciles pending work before admitting writers or scans. Simulated process exits
and storage-flush failures verify recovery and copy retention. Persistent I/O
failures require review and retain evidence rather than reporting success.

Whole-scope backup copies finish data and metadata before their final durability
pass. Every regular file and directory is synced from children to parents, then
the destination parent, before backup/restore verification can succeed. This
retains all final barriers while avoiding an extra per-file data sync during
copying. Destination performance must be measured with representative file counts
before a planned service stop.

No real power-loss test is performed. Recovery depends on the filesystem and NFS
server honoring acknowledged flushes. Process interruption tests do not prove
storage-controller caches or server power-loss durability.


### PDF downloads and normalization

Search prefers explicitly declared CBZ/CBR alternatives to PDF among matching
results while preserving pack priority and existing quality/identity checks.
Undeclared formats stay eligible; a known PDF is a fallback. GetComics discovery
looks ahead at most 100 result entries after its first match, so preference cannot
turn a successful lookup into an unbounded search. Queue pack/single and date
ordering are unchanged.

Transfers recognize structurally readable, unencrypted PDFs up to 1000 pages,
using image-bundled Poppler inspection. A PDF download no longer fails solely
because it is not a ZIP/RAR archive. Full page rendering and CBZ validation belong
to the optional [normalizer PDF policy](../komga/README.md#optional-pdf-reading-copies).
Enable that worker policy and existing import recovery to import uniquely matched
PDFs; Mylar does not rasterize or guess their metadata. Without that worker opt-in,
the PDF stays cached for review. Page-render failures never imply a successful
library import. Deploy this Mylar consumer before enabling worker PDF support.

### Converted comic metadata queue

The matching normalizer can opt into [automatic tagging after conversion](../komga/README.md#automatic-tagging-after-conversion).
Its primary-key `queueConvertedTag` API request follows the existing series rescan.
Mylar durably queues the exact converted path and digest, waits for a unique
downloaded catalog issue, and fills missing ComicInfo with Modern. Existing XML,
page bytes, extras and supported file attributes are preserved. Annuals use their
release volume. Settings must enable post-processing, metadata and Modern
ComicRack-only tagging. Unsupported settings wait without changing preferences.

The existing post-processing worker runs these jobs when its download import
queue is idle. **Post-processing → Converted comic tagging** shows up to 100
recent durable jobs, including waiting, retry, review and verified completion.
Transient tagging failures allow six attempts; an unmatched catalog path waits
up to 24 hours. If a rescan leaves a converted comic pointing at its old archive (including a normalized PDF),
the tagging queue can repair that exact location before tagging. This requires a
unique existing issue or annual, a missing original, and a CBZ matching the
normalizer's acknowledged checksum. It does not infer issue identity from a
filename. Later rescans preserve that established conversion mapping while the
file remains unchanged. Conflicts, deleted annuals, and replaced files stay for
review.

Small terminal identities remain in `workflow.sqlite` to suppress
old notification replays. Recovery checks the stored publication receipt before
another attempt, including after a crash between publication and queue completion.
Keep this journal with existing application backups. The API acknowledges
admission, not completed tagging. No new public endpoint, mount or privilege is
introduced. Deploy Mylar before the producer and retain prior images/state until
health and catalog/file preservation have been verified. The normalizer can independently enable `mylar.refresh_reader_after_tagging` to
refresh Komga metadata after verified completion, or leave it off for another
reader refresh workflow.


### Automatic library metadata maintenance

Activity settings includes two independent options, both off by default:

- **Automatically queue untagged library comics** discovers downloaded catalog CBZs without ComicInfo and admits them to the existing durable tagging queue.
- **Repair agreeing nested ComicInfo copies** reconciles exactly one root and one nested copy with agreeing series/issue identities. Root values win. Missing fields are merged, while nested page indexes and arc ordering stay in provenance. The original nested XML remains as `SourceMetadata.xml`; name collisions and conflicting identities require review.

Maintenance inspects one catalog entry per idle post-processing poll and waits one
hour between completed sweeps. Unchanged file identities avoid repeated archive
reads. Full archive validation and exact downloaded catalog ownership are required
before admission. Modern ComicRack tagging must be enabled. Existing tags and
supplemental files without a unique downloaded catalog issue are preserved.
Disabling discovery leaves already admitted missing-tag jobs in the tagging queue;
disabling nested repair pauses its pending jobs. Publication recovery still runs.

Post-processing shows **Converted and library comic tagging** and **Library metadata
maintenance**, including repair completion and review outcomes. Repairs reuse the
shared writer lock, v2 NFS publication, source staging, attribute checks and startup
recovery. No new service, dependency, mount, port or credential is required. Back up
`workflow.sqlite` and `modern-tagger-v2` with existing application state. Uncertain
publication retains source/recovery copies. A normal reader scan discovers repaired
tags; the normalizer's converted-file refresh option remains scoped to its own
conversion notifications.


## Reader metadata supplementation

Modern tagging adds deduplicated `Character:`, `Team:` and `Location:` labels to
`Tags` from established credits, making those credits visible as Komga/Kavita
filters. A missing `SeriesGroup` receives `Publisher: <publisher>`, which readers
can import as a collection. Existing custom labels and collections remain intact.
Future Modern tags receive these supplements; no-overwrite retains its existing
meaning and does not modify already-tagged archives.

For existing CBZs, the image provides an explicit offline supplement command. Run
it as the configured media UID/GID, with the existing writer coordination enabled:

```sh
docker exec --user 1000:1000 mylar3 python3 /app/mylar3/mylar/tagger_supplement.py /data/comics /data/manga
```

This defaults to a read-only preview and reports counts and field names without
provider requests or filenames. To apply, first back up complete application state
and verify an isolated restore under writer exclusion, following the update
workflow above. Supply `--apply --backup-root /config/mylar/private-supplement-backups`,
using an existing private directory owned by the media UID (mode 0700). The command
backs up each affected archive, restores and checks it before publication, then
verifies decoded pages/sidecars, archive comments, permissions, extended attributes
and completeness. It removes only its verified per-file temporary copies. Failures
stop the run and retain backups and publication recovery evidence. Do not delete
pending markers to resume; reconcile through the existing recovery owner.

A coordinated rename-and-supplement pass can reuse already restored archive copies
through `tagger_supplement.apply_preserved`. The coordinator first proves the reader
move at the unchanged archive hash, then supplies two distinct copies in a private
owned folder, the fresh expected hash and a newly journaled publication token.
The helper rechecks both copies and their full contents under writer exclusion,
uses the same native publisher and returns its receipt and before/after hashes.
It retains caller-owned copies for final catalog, payload and reader verification.
An existing token requires receipt reconciliation, not another publication attempt.
Do not derive supplemental labels for files with unverified credits.

The command uses the durable Modern publisher and shared writer lock. An unchanged
archive skips publication entirely, so a repeated run preserves its bytes. It does
not run ComicVine lookup, re-download books, or modify PDFs. Missing, nested or
ambiguous ComicInfo requires the separate existing metadata-repair workflow.
After applying, refresh the affected Komga libraries' metadata and verify imported
labels and collections; XML import, collection and read-list library options must
be enabled.

Optional `--policy /path/to/private-policy.json` accepts a JSON object of verified
ComicInfo values for the selected roots: `Genre`, `LanguageISO`, `AgeRating`, `Manga`,
`GTIN` (a valid ISBN), `SeriesGroup`, paired `StoryArc`/`StoryArcNumber`, and `Tags`.
For example, `{"LanguageISO":"en"}` fills missing language only in a verified
English collection. Policies apply to every selected archive: restrict the roots
appropriately, especially for ISBNs and reading orders. Existing nonempty fields
win; an existing arc never acquires a guessed position. Only `Tags` is extended.
Do not infer language, ratings, genre or arc order from titles or directory names.
Publisher collections are factual publisher groups, not inferred franchises.

Komga uses these fields for tags, series genres/language/ratings, collections,
ordered read lists, right-to-left direction (`Manga=YesAndRightToLeft`), and ISBNs.
See [Komga imports](https://komga.org/docs/guides/scan-analysis-refresh/) and
[Kavita ComicInfo](https://wiki.kavitareader.com/guides/metadata/comics/) for import
options and differences. Existing `Count` is preserved: ComicVine's current issue
count is not evidence that a series ended, and Kavita interprets nonzero `Count`
as an ended series. Supplementation does not assert completion.

This capability uses existing state and media mounts. Compose, environment,
preparation, stack metadata and ingress contracts require no additional settings.

## Verified release filename changes

The matching Komga worker can opt into [verified release naming](../komga/README.md#verified-release-naming).
Mylar resolves each existing primary CBZ owner and verifies native filename,
ComicInfo number, publication year and catalog identity. Primary-key-only versioned
`getReleaseNaming`, `renameLibraryFile` and `releaseNamingStatus` APIs share a durable
workflow journal and the existing media writer lock. Final names use dotted
separators and a hyphen before the scanner group. Explicit fractional and variant
issue numbers survive native parsing; numeric catalog-title suffixes stay separate
from the padded issue field. For an exact catalog-title match, explicit print
run, padded issue and publication-year fields are parsed independently, so a
four-digit issue number cannot replace the year. Actual archive names and bytes are preserved
during parser checks. A regular catalog issue without a filename year can use
agreement between its embedded Year and stored issue date only when its exact
ComicVine issue link is present. An explicit conflicting filename year, absent
identity evidence or an unknown catalog date remains for review.

Publication links the new same-folder path without overwriting a destination,
verifies its native identity, removes only the owned old link, and conditionally
updates that same catalog row. Its status remains unchanged. The inode, file
permissions, owner and supported ACL/user attributes remain identical. Startup
reconciles interrupted publication before admitting any media writer. An unresolved
content or ownership contradiction retains `release-v1.pending` for review.
An operator can explicitly replace a proven rejected attempt with a version-2
request naming its exact `retry_of` predecessor. It creates a new journal while
retaining the rejected record and requires unchanged source hash/inode/attributes
and catalog ownership/year. Ordinary retry remains forbidden; deploy the matching
worker and restore-verify retained state/copies before this guarded recovery.
Confirmed pack members capture their exact catalog owner, old path, archive hash
and file signature before publication. Naming and native metadata publication
atomically transfer every matching pack member to the verified final file before
clearing the writer fence or removing publication copies. Sidecars and pack history
remain intact. Concurrent stale reports cannot overwrite those transitions;
unconfirmed, changed or foreign members remain for review. The offline combined
metadata companion uses the same publication hook without initializing Mylar.
Deploy matching images before enabling the policy. Backups, reader verification,
bounded bulk application and rollback follow the owning Komga instructions.


## Publication correction evidence foundation

The image bundles a read-only payload verifier from the same immutable
archiving-utils artifact used by the matching normalizer, with source-built
libarchive 3.8.9. The official release tarball is SHA-256 pinned in the Dockerfile.
Both CPython/libarchive build stages and the runtime pin Ubuntu Jammy's
`liblzma-dev`/`liblzma5` pair to `5.2.5-2ubuntu1.2`. The development package
requires that exact runtime version, whose SONAME remains `liblzma.so.5`.
Update all three Dockerfile pins together after checking the official Ubuntu
package indexes. An installed older base library does not prove that its
matching development package remains available from the current archive.
The build uses the same pinned base as the runtime, runs upstream library tests
and keeps compilers and development headers in a separate stage. The runtime
selects the shared library under `/opt/libarchive` and verifies its loaded version
and path during the build. Its upstream license is retained at
`/opt/libarchive/share/licenses/COPYING`. Update the release URL, digest and loader
version assertion together, then verify compressed RAR decoding and the complete
native image gate before rollout.

The native image gate exercises ZIP, authored stored RAR4/RAR5 and 7z fixtures on the actual native Python runtime, including corrupt
payload refusal. There is no runtime download, extraction, new mount, port or
privilege. The copied artifact retains its license.

The verifier bounds input and expanded bytes to 4 GiB, individual payload members
to 512 MiB, metadata to 256 KiB and inventories to 4,096 members. It includes
exact names, sizes and full byte hashes of every regular member, including
sidecars and nested provenance, plus deterministic recognized page ordering.
Only valid, unambiguous root ComicInfo XML or ComicBookInfo/1.0 JSON is excluded
from the payload token. Empty directories remain audited separately. Corrupt,
linked, encrypted, ambiguous, changing or unsupported archives are unavailable.
Plain TAR requires complete termination; compressed TAR wrappers remain
unavailable until their complete integrity can be verified.

The image also installs the primary-key-only POST `publicationControl` API for
reviewed bootstrap, durable registration, explicit typed recovery and advisory
checks. Its bounded protocol and exact acceptance tokens are documented in the
[correction contract](../../specs/023-verified-publication-corrections/contracts/publication-corrections.md#authenticated-protocol-implementation).
Native observations come from the configured library and actual Mylar catalog;
requests cannot choose filesystem paths or supply current native proof.
Status reads existing state without media replay or initialization.

The startup adapter holds media work before database maintenance when publication
authority is missing, invalid or awaiting explicit recovery. Health and
`publicationControl` remain available. Ordinary UI/API requests, notification
polling, schedules and workflow ticks require admitted startup. After reviewed
bootstrap acceptance, restart Mylar to complete native initialization. A failed
database check retains the hold. Existing catalogs are never recreated after loss.

A virgin installation uses explicit `prepare-fresh` with reviewed backup/restore
evidence and exact bootstrap acceptance. This requires the primary API to be enabled
and its 32-character primary key configured privately in `config.ini` before startup.
The state root must already exist and contain no catalog, workflow registry, writer
namespace, fresh claim or SQLite sidecar. Interrupted creation stays held for review.
The first accepted creation permission is consumed before native catalog creation.

Native ordinary, annual, storyarc and oneoff postprocessing checks the actual
archive and proposed catalog owner under the shared writer before scripts,
tagging, duplicate handling, placement, cleanup and status changes. Discovery
requires one complete, unlinked archive candidate; ambiguous directories and
PDF candidates remain retained for review. Scripts invalidate earlier checks.
Review is a terminal retained outcome, not an import acknowledgement or another
failed-download search. Distinct payloads retain their existing eligibility.

Owned release renames and preserved metadata writes retain the original import
acknowledgement through separate terminal history. Prepare the private
`ordinary-import-continuity-v1` directory before the operation's consistent backup
and protected proof capture. Include it and `ordinary-import-v1.sqlite` in backup
and restore checks. Actual producer completion records the original pending
receipt and terminal evidence; passive reads cannot initialize history or replay
an operation. Missing original acknowledgement, changed receipts or uncertain
terminal evidence keep the item in review.

Archive repair requests also prepare the private `archive-history-v1` journal
under the existing native Writer before queue admission. Include that journal in
the operation’s consistent backup and restore verification before protected
execution. Its preparation, execution and independent verification records are
factual observations; they do not confirm ordinary import or authorize replay,
reader indexing or service resume. Passive status cannot create the journal.

Coordinated worker imports include a constrained `publication_handoff` in the
primary authenticated `forceProcess` request. Native Mylar verifies the actual
staged archive, exact native owner and complete current correction census under
its writer before queue admission. It records a durable submission attempt and
carries native-generated evidence into the processing queue. Another token for
the same exact native owner also stays held until attempt-history review. Processing checks
the stage again before capture or tagging and records a separate processing
attempt. Later publication checks require the same payload and owner. Root
metadata changes may preserve payload identity; substituted pages or owners
remain retained for review. Missing or changed evidence and repeated attempts
never create correction authority or trigger another failed-download search.
These attempt records stay outside the protected correction registry namespace.
Authenticated health advertises handoff version 1 only with readable workflow
state. Workers retain prepared receipts if that capability is absent or invalid.
Deploy matching worker and native images before admitting this handoff.

Guided requests additionally bind the exact command, source token, proposal
version and selected issue/series to queue admission. The native queue owns the
claimed/submitted transition, retaining an interrupted attempt for review.
Authenticated health separately advertises `guided_handoff` and
`maintenance_handoff` version 1. Typed maintenance requests cover pack catalog
lookup, pack verification reports, guided acknowledgements and maintenance
diagnostics. Maintenance diagnostics also require `maintenance_reports` version
1 and a fresh exact report binding. They verify the
actual shared archive, complete correction census and current catalog owner
before storing an attempt. A positive acknowledgement needs the current catalog
archive; caller-provided status alone cannot establish import completion.
Verified pack members and completed cleanup survive delayed reports. These
protocols do not admit naming or derivative transitions that still require review.

A registered correct archive can change its catalog filename through an exact
native owned rename that preserves archive bytes and rechecks the current owner,
complete correction census and captured fence at each checkpoint. Interrupted
renames remain held for review. Other source-to-target transitions require
separate verified ownership. Native copy operations can preserve
that path; moves, ordinary softlinks and deletion of that original remain held.
The guard uses the actual storyarc/oneoff operation settings, including forced
copies, and checks the complete cache cleanup set before its first deletion.
Unclassified cache files remain retained; changing entry sets or newly appearing
originals invalidate cleanup admission. Same-path softlinks are also held.
New Modern tagging jobs use a private transaction bound to the exact source,
owner, policy, correction census and recovery directories. Automatic temporary
outputs and manual no-overwrite handoffs require terminal receipt verification
before clearing only their own captured fence. Completed receipts retain a
bound terminal witness for later reading; this never authorizes receipt replay.
Changed or missing evidence keeps the job held. Manual metadata updates may
replace an eligible retained copy, newly converted CBZ or registered archive
while preserving publication payload and catalog ownership. The job binds exact before/after hashes,
file identities, attributes and publication receipt before displacement; passive
proof cannot recreate lost recovery state. A registered catalog name may resolve
only to this active job's verified before/displaced/after archive. Fresh complete
catalog claims, physical identities and all other matched owner facts stay checked.
Interrupted jobs with an exact immutable terminal witness can be explicitly
prepared with `prepare-tagging-completion` and accepted with `complete-tagging`.
Preparation requires reviewed backup and restore hashes. Completion rechecks the
archive, attributes, receipt, staging, current owner and complete correction
authority, then clears only the captured job's holds. A private completion ledger
and separate pending marker retain admission across interrupted clearance. This
operation never invokes a tagger or replays a media write. Earlier phases,
missing witnesses and changed facts remain held for review.
Owned publication receipt write failures return retained review before ordinary
recovery or further cleanup. Available prepared and displaced originals stay
retained, and the writer hold remains, including when a write reports failure
after replacing its receipt.
When publication protection is active, Legacy ComicRack tagging of CBZs uses the
same owned transaction and the bundled 1.3.5 CLI with private configuration and
offline explicit metadata. It never invokes upstream fallback cleanup or a Modern
child. Unsupported conversion and ComicBookLover policies return unsupported
before preparing a tagging intent, while native publication checks still enforce
import eligibility. Metadata the older parser cannot represent stays in review.
Outside publication mode, existing Legacy behavior remains.

Naming, rescan and worker enforcement still require the remaining
correction tasks before live rollout or a prevention claim.

When publication protection is active, direct SDK tagging and recovery require
an exact owned native producer before reading or advancing a receipt. Direct NFS
restore also binds the displaced archive and destination to that producer.
Unbound naming, standalone reader supplementation and nested metadata repair
remain review holds before media changes or new publication intents and pending
markers. Exact native owned naming and preserved root ComicInfo supplementation
have positive publication controls. The primary-key POST `combinedPublication` route journals exact private preparation, completes the rename and requires the worker's unchanged-hash reader restoration before applying preserved root metadata. Lost metadata acknowledgements validate closed tagging lineage rather than replaying the old rename. Originals remain retained until separate cleanup acceptance. After fresh native and reader acceptance, `combined_cleanup=1` enables the explicit combined-pass cleanup request. Its native owner binds independent producer history and current archive, catalog and complete census before retiring only its private original/restore pair. Uncertain cleanup, conversion and retained-repeat records hold ordinary startup even if no filesystem intent was written. Completed status observes immutable terminal proof without recreating files; completed ledger records alone never grant mutation rights. Matching image and live acceptance are still required.
Earlier naming journals
cannot authorize a new correction-aware transition. Standalone supplementation
also checks retained publication state, so a missing marker does not hide an
existing correction census. These holds preserve evidence for transitions without current native ownership
and explicit reviewed derivative lineage. Outside
publication mode, existing naming and metadata maintenance behavior is unchanged.

Native and worker publication guards pass source and actual-image acceptance in
the [correction plan](../../specs/023-verified-publication-corrections/plan.md).
The API does not authorize final import. Matching live rollout is still pending.
Rollout must follow the restore-verified update workflow above; published API
images alone do not establish prevention.


The primary-key `commitConvertedArchive` POST route publishes only a current-owned lossless container with identical member names, bytes and page order. Native Mylar owns target creation, conditional catalog relocation and original retirement under the shared writer. `convertedArchiveStatus` only observes durable terminal proof; uncertain requests cannot replay publication. Existing reader-owned sources, PDF derivatives, changed member names and legacy recovery jobs remain held. Workflow advertises `owned_conversion=1` and `combined_publication=1` only when their native modules and API routes are installed. These capabilities do not grant authority to caller-supplied records.

For explicit correction review, [the private plan tool](../../scripts/prepare-publication-corrections.py) verifies actual owner/archive/census and independent backup/restore evidence without changing Mylar or media. Its output is private and `executable=false`; registration still requires native preparation, and retained-repeat reconciliation requires a fresh current-census plan and explicit native acceptance. The primary-key `commitRetainedRepeat` POST route retains an exact registered wrong copy outside the scanned library before conditionally clearing its proved false catalog location. `retainedRepeatStatus` is passive; it preserves status and wanted intent for separate acquisition-history review. It never overwrites the correct archive or invents failed-release provenance. See [the input and readiness contract](../../specs/023-verified-publication-corrections/contracts/publication-corrections.md#private-correction-plan-preparation).

Reviewed nested metadata correction uses an explicit adopted relation, including
an exact original/derivative inventory and independently verified private backup.
The read-only `publicationControl` `prepare-lineage` action prepares the exact
reviewed request against current native state. Its prepare/adopt/recover
derivative actions protect both
payload variants and inherit all prior correct and rejected owners. Only the
primary-key POST `commitReviewedDerivative` route publishes the exact adopted
token; `reviewedDerivativeStatus` observes its completed proof. Workflow exposes
`reviewed_derivative=1` only with the installed producer, lineage, consumer and
routes. Ordinary discovery retains nested archives for review. Matching source,
image gates and live acceptance are required before using this correction.


Archive diagnostics retain failed ordinary inventory as review and expose a fixed
status and reason in postprocessing output and history. `archive_diagnostics=1`
advertises installed diagnostic functions only. Bounded stable-source reads keep
original bytes intact. The pure ZIP32 handler can prove preservation for one empty
directory entry missing its slash; diagnostics do not write its derivative or
permit import. RAR/7z results require separate decoder verification, and PDF
results use the existing conversion path. Native preparation, exclusive derivative
custody and reader-backed adoption remain required by the
[archive repair contract](../../specs/024-verified-archive-repair/contracts/archive-repair.md).
This capability does not establish live rollout or complete library acceptance.

Reader continuity retains a checkpointed zero-byte SQLite WAL with its paired
shared-memory file. It still rejects empty main databases, missing companions,
aliases and changed originals. SQLite queries run only against detached copies;
the original pair remains closed through repair and terminal verification.

Configured reader backups accept a unique writable `/config` bind mount or a
default named volume using Docker's `local` driver, with no nested config shadow. The
helper gets an explicit read-only bind of that original Source. Runtime mount
rows keep their original Type, Driver and Name. Backup manifests retain child
paths; the host consumer verifies both projection directions without rewriting
the original manifest. Pre-stop capacity checks measure the full reader config
and the owning forbidden-directory census before the strict stopped backup and
isolated restore. Before stop, the Parent checks the original volume metadata and empty driver options. Driver-mounted backends stay held because they may detach at last-consumer stop.

The source also installs primary-key-only POST `publicationControl` actions
`prepare-archive-repair` and `archive-repair-status`. Requests contain only
`version`, `action`, exact `owner` and a lowercase SHA-shaped `operation_id`.
Current catalog ownership supplies the source. Preparation verifies private repaired
bytes and separate original/restore custody. Status rechecks current facts and
retains incomplete operations without replay. Both actions retain false publication,
adoption and reader grants. They cannot replace a library file or confirm import.
Private local custody may retain an NFS-only ACL as sealed source metadata when
the local filesystem cannot store it. Both private byte copies still retain
identical portable attributes. Publishing or reversing on NFS requires the full
original ACL to be applied and verified there; local copies alone do not prove it.
Created copies, derivatives and receipts retain the original file-descriptor
identity through readback and later checks. Replacing a file with identical bytes
cannot establish a new custody baseline.
The pending and terminal markers for both negative retirement
(`negative-retirement-v1.pending`, `negative-retirement-v1.terminal-pending`)
and archive repair (`archive-repair-v1.pending`,
`archive-repair-v1.terminal-pending`) hold ordinary native/worker processing
and these preparation/status actions. The terminal successor keeps processing
held across retirement-marker removal and durable acknowledgement. Missing files
are the only absence condition; malformed or inaccessible markers still hold. The dedicated owning recovery consumer and
live acceptance remain required before repair adoption or writer release.

Archive repair adoption requests use the existing primary-key-only
`publicationControl` POST with `request-archive-repair-adoption` or
`archive-repair-adoption-status`, version 1, exact owner and operation ID. The
request records a bounded review job under the existing Writer. Its response
reports `queued-review`; it grants no mutation, import or cleanup rights.
The installed reader and adoption modules require a continuously checked owning
child with the actual configured native roots and stopped reader custody. Saved
queue receipts cannot reconstruct that custody. Their dedicated same-payload
local exchange retains the original, preserves every reader reference and limits the
catalog change to the owned archive size. Runtime installation, terminal recovery
and live adoption must pass the feature 024 acceptance gates before use.

Legacy release-name recovery also rechecks the original job's exact catalog
owner before creating a target link. Owner drift retains the recovery fence and
source without creating another library name. Protected rename transactions
retain their independent publication checkpoints.

The configured `archive-one` route uses the native service's exact existing
media bind, with the actual configured destination, original owner/group/modes
and complete sibling namespace. It does not change library permissions or move
the library into a bootstrap layout. A separate private retention child must
already exist outside scanned library roots on the same verified filesystem.
Preparation does not create that directory over an unverified remote mount.
The owning Parent checks the original media mapping and private retention,
stops the reader through its existing protocol, and verifies a full projected
reader-config backup/restore. The action compares the captured source with the
requested owner's actual catalog source under Writer before preparation and
adoption. Unrelated namespace drift, shadow mounts and changed originals hold.
Before lease initialization, the host operator seals the original temporary
observer helper's mount namespace private, preserving its read-only mounts,
then proves the actual kernel geometry. This transient Root operation is bound
to the retained session, process and namespace descriptors. It adds no service
capabilities or writable application mounts; missing acknowledgement holds.
The transient execute child sees that existing writable media ancestor, so
cooperating-writer exclusion remains required. The fixed repair steps and
terminal proof constrain the operation. Source checks and publication do not
complete production acceptance or release the experimental worker.

For an exact owning repair that has successfully reversed, the typed rollback
consumer clears its pending marker only after original archive, catalog and
reader verification. A durable successor retains the hold across uncertain
unlink or acknowledgement. A separate fresh rollback verifier observes the
original state without reconstructing a mutation capability.
`archive_repair_rollback=1` advertises code availability; it does not confirm
reader indexing, ordinary import or live repair acceptance.

Helper creation compares environment keys and values independently of Docker’s
returned list order. Duplicate keys and malformed entries are refused before
creation; changed, missing or additional values are refused before startup.
Subsequent custody checks retain the exact observed container profile.

The retained Root route uses transition v2 and terminal artifact v3. Matching
Native, Worker and Root consumers are required. Complete SQL preimages and
successors remain independently checked; canonical commitments remove duplicate
models from bounded wire payloads. See the
[retained contract](config/reader_recovery/CONTRACT-retained-pack.md).

The retained-pack Root profile v4 requires the existing local Restic container
named `restic`, with its original `/repository` and `/cache` mounts. It streams
app data into an encrypted snapshot and verifies one independent app restore.
Held books stay in place under complete original custody and hash checks.
An external Worker configuration is backed up as one exact JSON file, without
selecting its parent or unrelated siblings. Preflight samples live capacity with
strict original configuration refs. It does not require an unchanged database
across the whole preliminary scan. Each sampled file still closes against its
own original descriptor and metadata. These estimates grant no backup or
preservation proof. Under the owned pause, the genuine factory captures its
complete original census and checks fresh capacity before creating the encrypted
snapshot.
Older full-copy helper installations do not satisfy this profile. Verify the
matching Root installation and current operation before use. This adds no
permanent Compose mount, environment setting, port or service privilege. See
[app-only recovery](config/reader_recovery/CONTRACT-appdata-restic.md).

`publication_retained_delivery.py` is installed but disabled. It can create a fresh, bounded acceptance of a preserved existing target after an actual catalog event; it never creates a historical ordinary import acknowledgement. Current evidence is bound to the producing process. The source adds disabled primary-key POST `retainedDeliveryFinalize` and `retainedDeliveryStatus` hooks, with strict ordinary-purpose admission and typed response closure after serialization and writer release. Restart provenance, worker receipt consumption and matching installed semantic acceptance remain unfinished. It grants no placement, cleanup, Wanted-state or reader-index rights.

Selected pack reports derive the member's complete current catalog owner,
including an annual's release comic, and recheck it before committing the report.
A ready report establishes factual member evidence without an import ACK.
Retained recovery separately binds a reviewed current target path/hash and
resolves it again under Writer; missing ordinary destination history cannot
be replaced with a fabricated acknowledgement.

The disabled archive terminal path preserves the original live adoption or rollback capability, preparation, catalog and writer facts through the last physical checks. The reviewed same-child path uses that capability for fresh forward or rollback verification and history, then joins the original parent pipe and its current conversation sequence before acknowledging. Saved receipts cannot recreate the capability or pipe custody. The separate read-only worker path retains both original pipes and its own image ancestry through observation and release. Matching installed CLI and runtime, actual bind geometry, NFS and live acceptance remain required.

Configured NFS child projection joins the original Parent source retained by the
installation receipt to the declared installed copy using exact signatures,
source hash and bytes. The cohort and executing child then share that installed
copy's original Tree projection. Source and runtime incarnations remain distinct
in root evidence. This correction preserves the child self-path guard and does
not establish connected NFS or terminal acceptance.

The configured NFS host observer runs admitted `findmnt --json` children as
UID1000/GID1000 without supplementary groups so they can resolve private
owner-only staging directories on root-squashed exports. The owning Parent
retains Root identity and Docker dispatch retains its existing identity. Exact
source-derived command admission, mount/device comparisons and final custody
checks still apply; a failed observer remains held.

The configured plan13 hardlink probe binds the original private retention R
through searchable common G instead of binding a nested private fixture that
Docker cannot resolve on a root-squashed export. This temporary probe can access
the whole owned retention directory. Original R identity and descriptor custody,
the exact nested fixture, actual child mount rows and prepared-to-write metadata
continuity remain required. Unrelated retention entries must survive unchanged.
Common G and library L remain outside its writable mounts. Legacy probes retain
their fixture-only bind. The two checked probe source copies use child-tree
virtual destinations so protected host ancestry cannot block UID1000 reads.
Physical sources remain readonly with their original hash and identity checks.
The probe and native adoption also recognize the exact NFS source-suffix
namespace representation while retaining device, identity, access and mount
checks. The changed native module requires matching image/SDK proof. The
[shared isolated forward/rollback pair](../../specs/024-verified-archive-repair/evidence-history.md#shared-isolated-forward-and-rollback--2026-10-29)
now passes with connected factories, NFS and native/worker terminal consumption.
Live repair and complete-library acceptance remain open.

Control-tree checks avoid repeated metadata reads for identical original paths
within each closure pass. Conflicting facts and changes after callbacks still
refuse. Failure diagnostics include bounded original context frames without
exception text or private paths. Scope/runtime freshness remains 120 seconds;
local control checks do not prove configured latency or acceptance.

Owning metadata closure uses a finite vector separately in each pass. Local
reads remain Root-owned, while original G/L/R paths retain their bounded
no-follow owner-principal reads. Constructor-sealed code, defaults and actor
identities are checked after namespace callbacks; Root restoration, source and
geometry custody remain mandatory. No result is cached between passes or calls.
The held U attempt identified effective-runtime expiry before reader stop and
remains preserved. The later shared isolated pair uses a fresh verified
installation; live configured execution still requires its own admission.

The prospective archive plan13 path uses an explicit NFS rename/link protocol,
selected before any pending marker. Its transient child binds one nonce-scoped common
root containing exactly the private scanned library and a disjoint private retention
directory. Actual mount-ID/export joins, original directory FDs/full signatures,
stopped reader, inactive worker and exclusive cooperating Writer are required.
No independent process may write the selected names during that interval; file
permissions alone do not exclude same-UID/root actors, and NFS has no conditional
unlink-by-inode guarantee after the last CAS. Every link/unlink phase is durable;
uncertainty retains both revisions and holds without automatic restoration or
replay. This adds no permanent service mount, port, setting or privilege.
The exact plan13 disposable mapping verifies original role references and the
creator's canonical library path rather than requiring production `/data`
mounts. Legacy production mapping stays unchanged. This source compatibility
check adds no permanent mounts, ports, settings or operational admission.

The explicit disposable application bootstrap can initialize original fresh Mylar
state and request Komga library scans, ordered-page verification and progress
checks. It requires original private nonce-labelled containers, accepted images,
source/configuration bindings and the actual NFS mount instance. It does not itself create containers or accounts, produce plan13 or grant
connected-factory admission. The separately selected UID1000 creator adds only
finite original disposable container/network creation and pinned reader
enrollment, using the existing Polkit Docker prefix. It requires reviewed image,
DATA and dedicated NFS-scratch inputs. Host UID1000 access does not prove daemon
bindability through private NFS ancestors. Explicit disposable Creator v3 uses
new searchable `0711` scratch/common ancestors with private `0700` library and
retention leaves; local state remains `0700`. Legacy and production geometry
checks remain unchanged. Never change existing library, failed-fixture or export
permissions to bypass a refusal. Every operation requires matching published
source, checked supplier inputs and connected runtime evidence. The shared
isolated pair satisfies those gates for its exact fixtures; the permanent worker
stays Created. An explicit native-catalog helper can seed finite distinct fixture
identities into the real startup-created empty schema under the installed
Writer, then queue native processing. It requires actual completed catalog/file
observations before the reader scans those outputs. This is disposable fixture
seeding, not provider metadata import or ordinary import acknowledgement. Bootstrap
alone implies no connected acceptance. The shared isolated pair now verifies the
full producer, installed connected factories and NFS/native/worker terminals;
production and ordinary-import acceptance remain separate. See the
[owning protocol](../../specs/024-verified-archive-repair/contracts/archive-repair.md#prospective-nfs-renamelink-purpose)
and [source checkpoint](config/reader_recovery/GENUINE-ARCHIVE-SCENARIO.md).

Disposable Creator request v4 supports an explicitly selected RFC1918 IPv4 `/28`
when Docker's automatic address pools are exhausted. It checks current host routes
and Docker networks for overlap and verifies the created internal bridge's exact
IPAM before role creation and Bootstrap planning. This is an opt-in private fixture
request, with no permanent stack setting or ingress change. Refused generations
and their resources remain preserved; no automatic retry or network cleanup runs.

The image also installs the canonical negative-retirement reader cohort through
`patch_publication_reader_cohort.py`. Build checks verify exact module bytes and
shared SDK identities, while mechanical tests use separate temporary fixtures.
The canonical workflow owns its queue admission and rolling observations, so
installed workflow bytes remain exact. `scripts/sync-publication-reader.py`
refreshes the current finite cohort and configured-base pins together; its
`--check` mode rejects stale joins. Historical source fixtures remain frozen.
The cohort adds no settings, mounts, ports or privileges. Owning reader admission
remains held until the reviewed lifecycle parent and current producer pins are
installed and connected runtime, NFS and live terminal verification pass.

The build also runs 15 connected Writer-session controls. The existing parent
pipe seals the complete prelease census and carries enter, held and leave
messages; held challenges and idle checks make no Docker or API calls. The
terminal reply grants no rights: ACK remains inside the original Writer, and
independent parent and worker validation follows release. Ready and legacy
startup-held originals use the same strict census and process checks. Source
controls do not establish configured NFS or live terminal acceptance.

The reader recovery cohort also installs the canonical scope-birth helper. It
captures metadata in the selected child and hands the original inherited pipe
to lifecycle custody. Public recovery tools under `config/reader_recovery/` are
for checked temporary source mounts; they are absent from the final image.
Each recovery pipe retains one monotonic deadline from the Parent's remaining
phase budget. Backup challenges, scope birth and lifecycle custody share that
finite budget; repeated challenges cannot renew it. Expiry retains the unknown
outcome. A new observation still needs admission within 120 seconds. Once the
configured NFS interface admits its exact bytes, later checks use the same live
Channel, authenticated Parent exchanges, original reader epoch and unchanged
deadline. Writer-held checks use the existing heartbeat without Docker or HTTP.
Elapsed preparation time cannot invalidate that continuously checked lifetime;
saved documents and other interfaces cannot recreate it. Stopped-reader phase
custody likewise retains its first accepted record, owning Parent and deadline
while rechecking current stopped state, source files and backup joins.
Inherited pipe identities are captured before budget reads and checked again
before the channel is used.
Their library query keeps the original endpoint and credentials on stdin. When
native and reader share no original network, a disposable read-only helper uses
the original worker image and reader network namespace. It has no application
mounts, published ports, capabilities or daemon logging. Durable intent, exact
profile checks and exited-only cleanup remain mandatory; source checks do not
establish configured reachability. See the
[network-context contract](config/reader_recovery/CONTRACT-nfs-factual.md#original-library-query-network-context).
Their backup producer, provider and terminal observer require current source
pins and separately accepted parent custody. The dedicated archive provider
uses the existing owning preparation, adoption and rollback APIs. Its portable
NFS bridge derives paths from the complete original mount table and refuses
shadowed configuration or Writer paths. Local fixture checks do not establish
actual NFS support or live import acceptance. Parent admission stays disabled
while protected process observations, child database-pair facts and live
backup/NFS/terminal acceptance remain unfinished.

The image build preserves the pinned upstream config/main source bytes and closes
their group-write permission bits (config 0644, entry point 0755). The installed
cohort verifier checks both boundaries before accepting configured native scope.
The five Native files consumed by Root retained launch are normalized to 0644
after patching. The checked stage and final image both require regular,
single-link, Root-owned files without group or world write access. This includes
`api.py`, whose upstream permissions survive an in-place patch unless explicitly
closed. General required-SDK verification still checks bytes and preserves
unrelated upstream permissions. Neither image gate grants a live repair.
Standalone recovery loads Mylar’s fixed bundled-library directory alongside the
canonical package; the selected image remains the dependency provenance boundary.

The host terminal producer joins the original owning execute ACK, report and
terminal references before writing its private observation manifest. The fresh
child retains those references and independently checks current reader pairs;
it does not refresh the original backup custody. These source controls do not
release publication holds or establish live import acceptance.

Standalone retained-download recovery sources are present but disabled. The
canonical kernel/action have their own checked installer and copied-source
controls; the standalone host parent/backup helpers are not native package
modules. Their original six-frame pipe and full-state backup contracts do not
establish authenticated launch or actual namespace/runtime fitness. No
historical ordinary-import acknowledgement, cleanup, resume or index grant is
created. An accepted activation and protected runtime proof are still required.

Retained helper launch checks derive the primary network from the original
configuration and preserve network identity/configuration and unique environment
key/value pairs. They bind
the exact CREATE observation once, admit only the measured Docker startup and
natural-exit allocations, and keep same-container checks strict. Failed witness
acquisition holds the consumed attempt. The reader and installed-host copies use
identical shared checks and close profile, process and source originals after
callbacks. These controls do not replace configured repair or resume acceptance.

The image carries three read-only public authentication modules in
`/opt/mylar-publication-launch/auth/`. Their separate installer and 17 source
controls check exact bytes, file ownership and the five allowed fixture paths.
The final image copies those three modules and adds three empty root-owned
0444 bind targets directly under `/opt/mylar-publication-launch/`:
`installation-v1.json`, `inventory-v1.json`, and `public-ed25519.der`. Empty
placeholders are not enrollment or authority; existing authentication refuses
empty documents. The final image build checks their exact namespace, type,
ownership, permissions, empty bytes and independent links.

The standalone recovery policy v3 retains exactly three additional read-only
regular-file binds from anchor layout v2, using the fixed root-owned
`/etc/mylar-publication-launch/child/` directory to those same three canonical
container basenames. It preserves the original native image and every original
mount, and rejects writable, missing, extra, duplicated, foreign-source and
protected-native-path overlays. It does not change ordinary Compose mounts,
networking, privileges, startup, or processing admission. Legacy profiles retain
their exact no-additional-mount rule.

This host policy uses the existing local Restic owner for an app-only snapshot
and an independent Native/reader app restore. It retains all four original
source roles, including the selected retained source and existing target, under
their original hash, metadata and custody checks. Neither selected media file
is copied into the snapshot or restore. Capacity admission measures app data,
repository space and SQL scratch. The matching reviewed Root installation and
configured acceptance remain required. See
[the app-only recovery contract](config/reader_recovery/CONTRACT-appdata-restic.md).

Explicit root maintenance `provision_original_anchors()` in the reviewed host
broker copies only the three original public files from fixed
`/etc/mylar-publication-launch/reviewed-child/`. It first verifies existing root
enrollment, deployment, revised logical policy and exact anchor/inventory/key
hash joins. The operator must already have reviewed the source inventory,
selected image/profile, deployment and key enrollment; this function does not
create a signing key, enroll a deployment or infer approval from file presence.
It accepts no caller paths, callbacks, commands or mount descriptions. Copies
are exclusive, immutable, independently created leaves; unknown or partial
existing destinations refuse. Repetition accepts only the exact complete bytes
and modes. Originals and created identities close after namespace callbacks.
The root host signing key is never mounted or copied into a child.

This source composition needs a new exact image/layout proof and a fresh reviewed
installation/enrollment before configured use. Full configured authentication,
namespace/UID1000 access, lifecycle, backup/restore and retained catalog-to-ACK
acceptance remain operational gates. An image build does not release the
processing hold.


DDL worker status updates retain their original queue generation and release
provenance. A removed or replaced row is not recreated by a status-only update;
changed owner/date/handoff state retains the source for review. Initial full
provider capture remains unchanged. Existing skeletal rows do not acquire
reconstructed owners from this correction. `patch_ddl_status_retention.py` runs
after the existing queue adapters, and the installed-image gate exercises
`test_status_retention.py` against the actual installed native source.

## Published recipe image

The stack defaults to the qualified `ghcr.io/bolens/homelab-mylar3:08db04be13a3-homelab.1@sha256:5826cb8f9772d7b7fffdc80899a9f9e844de77131976dcb46fb91c2d2e6c910a` image.
`MYLAR3_IMAGE` in `stack.env` selects another image; re-run preparation to
refresh the generated `.env` mirror. Back up and restore-verify app data before
recreation. Keep mounted libraries and downloads outside routine image-update
backups, restore drills and verification. Preserve their mount definitions.

Pull the selected image before using `up --no-build --pull never`. Local builds
remain available with an explicit local image selector (for example
`MYLAR3_IMAGE=homelab/mylar3:local`); a digest-pinned published reference is
not a build output tag.
