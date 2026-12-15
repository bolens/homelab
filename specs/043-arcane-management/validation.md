# Arcane management validation

Accepted on 2026-11-13 after the prospective specification and rollout.

## Runtime acceptance

- Manager and outbound edge agent run the reviewed, digest-pinned 2.17.3 images. No management host ports are published.
- Both named environments are online. The authenticated API inventory matches all native Docker container IDs, including stopped containers: 363 local and 63 remote at verification.
- The canonical hostname follows the stack/service name. The browser reaches the versioned login page through Caddy and Cloudflare. Valid owner login succeeds. Anonymous management and the bootstrap password return 401.
- Five canonical credential fields have exact Infisical read-back. Manager and agent runtime keys match those values. Cache-backed recreation succeeds without an Infisical fetch.
- Both former management components are stopped with restart disabled. The remote host's native boot inventory now starts the new agent. During initial manager installation, existing workload container IDs and running sets were preserved. Application adoption below subsequently recreated selected workloads.
- Former Kuma HTTP and agent-push monitors are paused with history retained. Three replacement checks pass, using existing notification associations. The remote reporter names the new agent. Both Prometheus Blackbox probes report success and no active former-manager target remains. Critical alert selectors and Grafana navigation use Arcane.

## Recovery and cleanup

Verified encrypted Restic receipts cover the pre-change app state, monitoring state, remaining retirement configuration and final state. Each archive restored exactly. The final archive includes both Arcane databases and signing state, restricted runtime caches, the retained former-manager volume, Kuma's consistent database and a consistent Infisical dump. All restored SQLite files pass integrity checks. The manager has one user and two environments, and Kuma retains 210 monitors. The Infisical dump restores on an isolated compatible PostgreSQL engine.

No media was selected and no application volumes were deleted. Disposable restores, database staging, fetched credentials and upstream review source are removed after acceptance. Restricted runtime caches, compact receipts and recovery snapshots remain. Restic retention is unchanged.

A pre-existing recursive DNS negative cache required a temporary routing-only DNS override for this one new hostname. After the recursive cache expired, the exact-host rule was removed and the original empty per-link settings were restored. Other resolver policy remains unchanged.

## Repository acceptance

- Role-specific secret delivery: four unit tests pass, covering role isolation, invalid keys, output permissions and failed-fetch/overwrite preservation.
- Isolated preparation runs preserve existing operator files, refresh only the documented env mirror and start no services.
- Both original manager and standalone agent Compose models render quietly with synthetic inputs.
- Metadata, shell, Markdown, YAML, generated catalog/topology/Pages checks and `make validate` pass.
- Managed credential values are absent from the bounded public artifacts. Private runtime inputs are excluded from publication checks.
- The generated PostHog bundle is skipped. Existing Stoat and Unbound optional-example warnings remain.

Public examples remain portable. Private deployment wrappers and compact receipts record exact snapshot IDs and operational paths. No Git commit, push or merge was performed in the existing mixed checkout.

## Automation follow-up

Native settings and job state verify hourly checks and installs with an eight-hour delay on both environments, bounded auto-heal, weekly resource-limited vulnerability scans, and image-only pruning roughly every four days for unused images older than one week. Stopped-container, volume, network and build-cache pruning remain disabled. Custom-build cohorts, existing exclusions, infrastructure and guarded workflows retain their exclusions. A read-only custom-image source watch runs every six hours.

The remaining 93-container inventory is complete: 92 upstream applications were
adopted and one actual custom rTorrent build remains excluded from installation.
Together with the seven previously adopted containers, 99 upstream applications
have effective delayed update policies: 80 local and 19 remote. Repository
version and digest pins remain for Dependabot. Existing infrastructure,
stopped-service and workflow guards are restored. The custom build retains
source-update visibility.

Arcane's workers load all 81 private projects, including their current declared
environment values and updater policies. Thirteen scoped updater dry-run batches
pass without applying updates. Every approved application has a mutable upstream
reference, strategy `auto`, delay `8` and pull policy `missing`. All 93 scoped
containers pass native health, image-content, runtime-contract, static-address
and DNS-alias checks. Weekly scans and pruning are scheduled, not manually
executed as acceptance tests.

Per-application encrypted recovery points have verified coverage and isolated
restore evidence. SQLite checks use native application engines where required.
PostgreSQL, MariaDB, Redis, MongoDB and embedded PostgreSQL checks use compatible
native exports or isolated restores. TubeArchivist's Elasticsearch recovery uses
a native snapshot with matching restored index counts and document samples.
Mailpit's temporary SQLite database and WAL were restored into persistent storage
before its same-image recreation. A later vault-matching Outline credential
refresh was preserved.

Plex's primary library and watch-state records pass native SQLite checks.
Expiring guide records are separate from those preservation checks. Its bundled
server version matches the pre-change runtime, and the startup downloader no
longer bypasses the update delay. Lidarr's artist settings, manually selected or
owned albums, file identities and valid track bindings match its recovery point.
Native orphan cleanup and automatic catalog refresh account for its derived
record differences. Immich's regenerated mount probes are separate from original
photos. IPFS's identity, pins and mutable-filesystem root pass native isolated
checks with hash verification, before and after adoption. Its original block
files remain unchanged during those drills. Temporary native writes use an
isolated copy-on-write view rather than modifying the originals.

Media, completed downloads, document originals and other held payloads remain
in place. Their evidence uses bounded inventories and hashes, with full in-place
hashes for the small IPFS block set. These checks do not establish whole-library
byte preservation or recovery of media absent from app-data-only backups.

The final management-state archive restores exactly. Four restored Arcane SQLite
databases pass integrity checks, all 81 private project sources match, and both
vault-delivered offline caches restore exactly. It also retains the per-app
recovery receipts and configuration inputs. Disposable restores, database staging,
upstream review source, downloaded tooling and temporary remote backup credentials
are removed. The verified remote Compose recovery CLI remains available. Runtime
sources, required offline caches, compact receipts, retired management data and
normal Restic recovery points remain. Snapshot retention is unchanged, and the
operation's privileged supervisor has stopped.


## v3.0.0 acceptance — 2026-11-15

Bamboo manager and Grove outbound agent now run matching digest-pinned v3.0.0
images. Both schema-94 data stores were quiesced, archived through the existing
Restic repository, restored exactly and checked with SQLite before deployment.
An isolated migration rehearsal used restored copies without a Docker socket or
external network. Both migrated to schema 115 with stable owner/environment
identities and unchanged private project sources.

Live owner login succeeds. HTTPS health returns 200 and anonymous management
returns 401. Both hosts report online; all 81 projects load through the renamed
agent API. All four live SQLite databases pass integrity checks. Project source
hashes and unrelated native Docker container generations match their baselines.
Twenty-five automation settings per host preserve their intended values, including
the eight-hour update delay, custom-image exclusions, bounded auto-heal, weekly
resource-limited vulnerability scans and image-only pruning approximately every
four days. Native cron migration converts six fields to five. Scheduled jobs have
future runs; existing custom rebuilds remain excluded. Repository pins are retained.

Infisical remains canonical. Existing encryption keys, pairing token and owner
password were preserved. The stable vault entry names require no rotation; role
cache output and deployment inputs now use v3's `ARCANE_` environment names. Both
existing role caches were rendered and checked against vault values. Recovery
wrappers use the current names and manager cache precedence.

The v3 outbound agent deliberately starts no HTTP listener. Its shared CLI health
command therefore fails against localhost even with a working tunnel. The agent
contract disables that invalid HTTP probe. Authenticated connection and remote
Docker inventory verify its readiness; manager native health remains enabled.
All three existing Arcane Uptime Kuma monitors are active and up. Both services
have zero restarts after the accepted deployment.

Four focused secret-delivery tests, generated catalog/topology checks,
`git diff --check` and `make validate` passed. Private upgrade receipts retain
exact snapshot identifiers, recovery paths, image digests and acceptance details;
public documentation contains no credential values or resolved live configuration.

The final deployment-input archive restores byte-for-byte from Restic. Both
verified pre-upgrade application-data recovery points are retained. Disposable
restores, extracted upstream source, full review payloads and temporary secret
exports were removed. Required runtime caches and restricted recovery sources
remain. Normal snapshot retention is unchanged, and the privileged supervisor
has stopped. Current operational recovery instructions are recorded privately.
