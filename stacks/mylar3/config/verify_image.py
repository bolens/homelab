"""Run inside a candidate image without live mounts, networking, or app startup."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os
import ast
import hashlib
import json
import stat
import shutil
import subprocess
import sys
import tempfile
import time
import argparse

FIXES = Path(__file__).parent
# These owning suites use independent temporary source/database/media/cache roots.
# Shared-source patch and legacy suites remain serialized.
# Export/composed retained API suites run only in the mandatory copied API family,
# where their exact generated api.py fixture exists; direct execution lacks that fixture.
# Start the longest isolated suite first so it cannot become a serial tail.
OWNING_SUITES = ('test_publication_tagging.py', 'test_publication_conversion.py', 'test_publication_reconcile.py',
    'test_publication_lineage.py', 'test_publication_derivative.py',
    'test_reviewed_derivative.py', 'test_combined_publication.py',
    'test_combined_cleanup.py', 'test_closed_supplement.py', 'test_publication_archive_repair.py',
    'test_publication_archive_diagnostics.py', 'test_publication_archive_history.py', 'test_publication_archive_route_history.py', 'test_publication_retained_delivery.py', 'test_publication_retained_finalize.py', 'test_retained_native_operation.py', 'test_publication_archive_terminal_originals.py', 'test_publication_archive_same_child.py', 'test_publication_archive_admission.py',
    'test_publication_archive_owned.py', 'test_publication_archive_preparation_existing.py', 'test_publication_archive_lifecycle_binding.py', 'test_publication_archive_owned_api.py', 'test_publication_archive_adoption.py', 'test_publication_archive_nfs.py', 'test_publication_archive_rollback.py', 'test_publication_archive_verifier_vectors.py', 'test_publication_reader_lifecycle.py', 'test_publication_native_configured_scope.py', 'test_publication_negative_purpose.py', 'test_publication_archive_connected.py')


def owning_sources(destination):
    # This checked public map is also the finite copied API fixture closure.
    # Never enumerate local config: it can contain ignored operational state.
    map_path = FIXES / 'import_api_control_sources.json'
    recovery_map = FIXES / 'reader_recovery/source-manifest.json'
    auth_map = FIXES / 'standalone_launch_auth_sources.json'
    auth_before = os.lstat(auth_map)
    auth_ancestors = {}
    for parent in (auth_map.parent, *auth_map.parent.parents):
        value = os.lstat(parent)
        assert stat.S_ISDIR(value.st_mode)
        auth_ancestors[parent] = (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid)
    map_before = os.lstat(map_path)
    recovery_before = os.lstat(recovery_map)
    rows = json.loads(map_path.read_bytes())
    auth_rows = json.loads(auth_map.read_bytes())
    assert isinstance(auth_rows, list) and len(auth_rows) == 5
    expected_auth_paths = {'patch_publication_launch_auth.py', 'test_publication_launch_auth.py',
        'standalone_launch_auth/standalone_launch_auth.py', 'standalone_launch_auth/v3_auth_core.py',
        'standalone_launch_auth/private_crypto.py'}
    assert all(type(row) is dict and set(row) == {'path', 'sha256'} and type(row['path']) is str
        for row in auth_rows)
    assert {row['path'] for row in auth_rows} == expected_auth_paths
    rows.extend(auth_rows)
    assert isinstance(rows, list) and rows
    recovery = json.loads(recovery_map.read_bytes())
    rows.extend({'path': 'reader_recovery/' + name, 'sha256': value['sha256']} for name, value in recovery['files'].items())
    paths = {}
    for row in rows:
        assert set(row) == {'path', 'sha256'}
        relative = Path(row['path'])
        assert not relative.is_absolute() and relative.parts and all(part not in ('.', '..') for part in relative.parts)
        assert relative.as_posix() not in paths or paths[relative.as_posix()] == row['sha256']
        assert isinstance(row['sha256'], str) and len(row['sha256']) == 64 and all(c in '0123456789abcdef' for c in row['sha256'])
        paths[relative.as_posix()] = row['sha256']
    # This unchanged owning suite is outside the API control family's map.
    paths.setdefault('test_publication_archive_route_history.py', None)
    paths['import_api_control_sources.json'] = None
    paths['reader_recovery/source-manifest.json'] = None
    paths['standalone_launch_auth_sources.json'] = None
    originals = {}
    ancestors = dict(auth_ancestors)
    def signature(value):
        return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
                value.st_ctime_ns, value.st_mode, value.st_uid, value.st_gid, value.st_nlink)
    assert signature(os.lstat(auth_map)) == signature(auth_before)
    assert signature(os.lstat(map_path)) == signature(map_before)
    assert signature(os.lstat(recovery_map)) == signature(recovery_before)
    # Capture all original leaves before the first copying/hash callback.
    for name in sorted(paths):
        parent = (FIXES / name).parent
        while parent != FIXES.parent:
            node = os.lstat(parent)
            assert stat.S_ISDIR(node.st_mode)
            fact = (node.st_dev, node.st_ino, node.st_mode, node.st_uid, node.st_gid)
            assert parent not in ancestors or ancestors[parent] == fact
            ancestors[parent] = fact
            parent = parent.parent
        value = os.lstat(FIXES / name)
        assert stat.S_ISREG(value.st_mode) and value.st_nlink == 1
        captured = signature(value)
        if name == 'import_api_control_sources.json':
            assert captured == signature(map_before)
        if name == 'standalone_launch_auth_sources.json':
            assert captured == signature(auth_before)
        if name == 'reader_recovery/source-manifest.json':
            assert captured == signature(recovery_before)
        originals[name] = captured
    for name, expected in paths.items():
        source = FIXES / name
        content = source.read_bytes()
        assert signature(os.lstat(source)) == originals[name]
        if expected is not None:
            assert hashlib.sha256(content).hexdigest() == expected, name
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as output:
            output.write(content)
        target.chmod(originals[name][5] & 0o777)
        assert target.read_bytes() == content
    for parent, original in ancestors.items():
        node = os.lstat(parent)
        assert (node.st_dev, node.st_ino, node.st_mode, node.st_uid, node.st_gid) == original, str(parent)
    for name, original in originals.items():
        assert signature(os.lstat(FIXES / name)) == original, name


def owning_suite(test, environment):
    assert test in OWNING_SUITES
    started = time.monotonic()
    # Independent media roots do not isolate tests that deliberately chmod or
    # replace their loaded source. Give every parallel actor its own source too.
    with tempfile.TemporaryDirectory(prefix='mylar-owning-controls-') as directory:
        private = Path(directory) / 'fixes'
        private.mkdir()
        owning_sources(private)
        result = subprocess.run([sys.executable, '-B', str(private / test)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            env=environment)
        print(f'Owning image suite duration: {test}: {time.monotonic() - started:.3f}s', flush=True)
        return result


def ordinary_pipeline_controls(source, directory):
    """Compare genuine installed Mylar with the freshly maintained source map."""
    expected = {}
    for path in sorted(source.glob('*.py')):
        assert path.is_file() and not path.is_symlink(), 'ordinary pipeline expected regular source'
        expected[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(expected) == 182, 'ordinary pipeline expected complete native source'
    target = Path(directory) / 'ordinary-pipeline-expected.json'
    raw = (json.dumps(expected, sort_keys=True, indent=2) + '\n').encode()
    with target.open('xb') as handle:
        handle.write(raw)
    checksum = hashlib.sha256(raw).hexdigest()
    subprocess.run([sys.executable, '-I', '-B', str(FIXES/'ordinary_pipeline/run.py'),
                    '--expected-map', str(target), '--expected-map-sha256', checksum],
                   check=True, timeout=1000)

def config_scope_preflight(source, *, installed):
    # Fail before broad suites on stale pins; this check grants no admission.
    import patch_config_retention as retention
    scope = (FIXES / 'publication_native_configured_scope.py').read_bytes()
    tree = ast.parse(scope, feature_version=(3, 10))
    pins = [n.value.value for n in tree.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == 'CONFIG_SHA' for t in n.targets)
            and isinstance(n.value, ast.Constant)]
    assert len(pins) == 1 and type(pins[0]) is str and len(pins[0]) == 64, 'Configured scope Config pin shape'
    actual = (source / 'config.py').read_text()
    patched = retention.patched_source(actual)
    assert hashlib.sha256(patched.encode('utf-8')).hexdigest() == pins[0], 'Configured scope Config pin stale'
    if installed:
        assert patched == actual, 'Configuration retention guard is not installed'
        assert (source / 'publication_native_configured_scope.py').read_bytes() == scope, 'Installed configured scope source differs'


def health_scope_preflight(source):
    import patch_diagnostics_api as diagnostics_patch
    diagnostics_patch.checked_health((source/'api.py').read_text())
    assert (source/'worker_health.py').read_bytes() == (FIXES/'worker_health.py').read_bytes(), 'Installed health source differs'


def selected_owning_suites(phase):
    assert phase in ('all', 'remaining'), 'Unknown verification phase'
    return tuple(name for name in OWNING_SUITES
                 if phase == 'all' or name != 'test_publication_tagging.py')


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--phase', choices=('all', 'remaining'), default='all')
PHASE = parser.parse_args().phase
# A separate BuildKit branch uses one child; keep combined owning concurrency at four.
OWNING_WORKERS = 3 if PHASE == 'remaining' else 4

subprocess.run([sys.executable, '-I', '-B', str(FIXES / 'test_verify_status_routing.py')], check=True)
subprocess.run([sys.executable, '-I', '-B', str(FIXES / 'test_tagging_stage_inputs.py')], check=True)
subprocess.run([sys.executable, '-I', '-B', str(FIXES / 'test_tagging_stage.py')], check=True)
subprocess.run([sys.executable, '-I', '-B', str(FIXES / 'ordinary_pipeline/test_gate.py')], check=True)
if Path('/opt/archiving-utils/lib/archive_backend.py').is_file():
    config_scope_preflight(Path('/app/mylar3/mylar'), installed=True)
    subprocess.run([sys.executable, '-B', str(FIXES / 'test_status_retention.py'), '/app/mylar3/mylar'], check=True)
    health_scope_preflight(Path('/app/mylar3/mylar'))
    subprocess.run([sys.executable, '-B', '-c', """import importlib
from pathlib import Path
import sys
from mylar import media_writer, workflow_store
fixes = Path(sys.argv[1])
installed = Path('/app/mylar3/mylar')
modules = {}
for name in ('publication_identity_adoption', 'publication_identity_readers',
             'publication_identity_maintenance', 'publication_filesystem_binding'):
    module = importlib.import_module('mylar.' + name)
    path = Path(module.__file__)
    assert path == installed / (name + '.py') and path.resolve() == path
    assert path.read_bytes() == (fixes / (name + '.py')).read_bytes()
    modules[name] = module
maintenance = modules['publication_identity_maintenance']
assert maintenance.COMMIT_BINDINGS is None
assert maintenance.Writer is media_writer.Writer and maintenance.Store is workflow_store.Store
assert callable(maintenance.Maintenance.prepare) and callable(maintenance.Maintenance.commit)
assert callable(modules['publication_identity_readers'].durable_identity)
assert callable(modules['publication_filesystem_binding'].observe)
""", str(FIXES)], check=True, env=dict(os.environ, PYTHONPATH='/app/mylar3:/app/mylar3/lib'))
    subprocess.run([sys.executable, '-B', str(FIXES / 'test_patch_cache_admission.py'), '/app/mylar3/mylar'], check=True)

# Public source controls run even when the upstream image has no installed auth.
subprocess.run([sys.executable, '-I', '-B', str(FIXES/'test_publication_launch_auth.py')], check=True)
subprocess.run([sys.executable, '-I', '-B', str(FIXES/'test_standalone_anchor_composition.py')], check=True)
# Build-only source controls; public host files grant no installation authority.
subprocess.run([sys.executable, '-I', '-B', str(FIXES/'test_authenticated_standalone_copy.py')], check=True)
subprocess.run([sys.executable, '-I', '-B', str(FIXES/'run_authenticated_standalone_controls.py'),
                '--backend', 'target', '--family',
                'all' if Path('/opt/archiving-utils/lib/archive_backend.py').is_file() else 'broker'], check=True)
if Path('/opt/archiving-utils/lib/archive_backend.py').is_file():
    import patch_publication_launch_auth as auth_install
    auth_install.verify_installed('/opt/mylar-publication-launch/auth', allow_empty_targets=True)

if Path('/opt/comictagger/bin/python').exists():
    assert Path('/opt/ddl-transport/bin/python').is_file(), 'Custom image is missing its required optional discovery runtime'
    assert Path('/opt/archiving-utils/lib/archive_backend.py').is_file(), 'Custom image is missing its pinned archive verifier'
    subprocess.run([sys.executable, str(FIXES / 'test_publication_guard.py')], check=True)
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / 'mylar'
    shutil.copytree('/app/mylar3/mylar', source)
    library = Path(directory) / 'lib/mega'
    library.mkdir(parents=True)
    shutil.copyfile('/app/mylar3/lib/mega/mega.py', library / 'mega.py')
    templates = Path(directory) / 'data/interfaces/default'
    templates.mkdir(parents=True)
    for name in ('queue_management.html', 'manage.html', 'base.html', 'searchresults.html', 'config.html', 'weeklypull.html', 'history.html', 'index.html', 'upcoming.html', 'maintenance_base.html', 'login.html'):
        shutil.copyfile('/app/mylar3/data/interfaces/default/' + name, templates / name)
    subprocess.run([sys.executable, str(FIXES / 'apply_patches.py'), str(source)], check=True)
    # The upstream Config reaches its final bytes only after the full ordered installer.
    config_scope_preflight(source, installed=False)
    import patch_publication_processing as import_processing_patch
    assert import_processing_patch.patched_source((source/'PostProcessor.py').read_text()) == (source/'PostProcessor.py').read_text()
    assert (source/'ordinary_import_history.py').read_bytes() == (FIXES/'ordinary_import_history.py').read_bytes()
    assert (source/'ordinary_import_continuity.py').read_bytes() == (FIXES/'ordinary_import_continuity.py').read_bytes()
    assert (source/'publication_retained_delivery.py').read_bytes() == (FIXES/'publication_retained_delivery.py').read_bytes()
    assert (source/'publication_retained_finalize.py').read_bytes() == (FIXES/'publication_retained_finalize.py').read_bytes()
    import patch_ordinary_import_observation as observation_patch
    import patch_retained_delivery_api as retained_api_patch
    assert observation_patch.patched_source((source/'api.py').read_text()) == (source/'api.py').read_text()
    assert retained_api_patch.patched_source((source/'api.py').read_text()) == (source/'api.py').read_text()
    for name in ('ordinary_import_observation.py', 'publication_retained_api.py', 'native_writers.py'):
        assert (source/name).read_bytes() == (FIXES/name).read_bytes()
    # The pristine upstream lane has no optional archive backend. Its exact
    # API/continuity controls run here; the custom image must run both families.
    api_family = 'all' if Path('/opt/archiving-utils/lib/archive_backend.py').is_file() else 'observation'
    print('Public import API control family: ' + api_family, flush=True)
    if api_family == 'all':
        assert Path('/opt/comictagger/bin/python').is_file(), 'Full pipeline gate requires its real metadata runtime'
        assert Path('/opt/archiving-utils/bin/archiving-utils').is_file(), 'Full pipeline gate requires its real archive utility'
        ordinary_pipeline_controls(source, directory)
    else:
        print('Lightweight upstream gate: no genuine ordinary-pipeline runtime proof', flush=True)
    subprocess.run([sys.executable, '-I', '-B', str(FIXES/'run_import_api_controls.py'),
                    '--family', api_family], check=True)
    # Finite copy regressions run in both upstream and custom-backend lanes.
    subprocess.run([sys.executable, '-I', '-B', str(FIXES/'test_import_api_copy.py')], check=True)
    subprocess.run([sys.executable, '-I', '-B', str(FIXES/'run_standalone_controls.py'),
                    '--family', 'all' if api_family == 'all' else 'mechanical'], check=True)
    subprocess.run([sys.executable, str(FIXES/'test_ordinary_import_continuity.py')],check=True)
    subprocess.run([sys.executable, '-c', "from pathlib import Path; import mylar; from mylar import publication_retained_delivery as r, publication_archive_owned as o, publication_native as n, ordinary_import_history as h; from mylar import publication_retained_finalize as f; assert f.ENABLED is False and f.o is o and f.r is r; assert callable(f.finalize) and callable(f.status_existing); assert callable(n.finalize_retained_delivery) and callable(n.retained_finalization_status); assert r.__name__=='mylar.publication_retained_delivery'; assert Path(r.__file__)==Path(mylar.__path__[0])/'publication_retained_delivery.py'; assert r.ENABLED is False; assert r.o is o; assert all(callable(getattr(r,k,None)) for k in ('prepare_existing','verify_ack','status_existing','RetainedDeliveryAcceptance')); assert callable(n.accept_retained_delivery); assert callable(n.retained_delivery_status); assert callable(h.confirmed_retained)"], check=True, env=dict(os.environ, PYTHONPATH=str(source.parent) + ':/app/mylar3:/app/mylar3/lib'))
    subprocess.run([sys.executable, str(FIXES/'test_ordinary_import_history.py')],check=True)
    subprocess.run([sys.executable, str(FIXES/'test_ordinary_import_migration.py'),str(source)],check=True)
    subprocess.run([sys.executable, '-I', '-B', str(FIXES/'test_native_terminal_dispatch.py'), str(source)], check=True)
    if not Path('/opt/archiving-utils/lib/archive_backend.py').is_file():
        subprocess.run([sys.executable, '-B', str(FIXES / 'test_status_retention.py'), str(source)], check=True)
    for test in ('test_ddl_status.py', 'test_ddl_responses.py', 'test_ddl_exhaustion.py', 'test_tagger_timeout.py', 'test_ddl_mirror_retries.py', 'test_health.py', 'test_unnumbered_issues.py', 'test_ddl_resume.py', 'test_ddl_requeue.py', 'test_queue_progress.py', 'test_queue_control.py', 'test_verified_transfer.py', 'test_cache_admission.py', 'test_cache_policy.py', 'test_cache_transfer.py', 'test_cache_providers.py', 'test_cache_ddl.py', 'test_queue_views.py', 'test_search_fallback.py', 'test_search_cooldown.py', 'test_prowlarr_identity.py', 'test_pp_monitor.py', 'test_archive_monitor.py', 'test_ddl_ui.py', 'test_history_ui.py', 'test_catalog_ui.py', 'test_pullist_ui.py', 'test_manage_ui.py', 'test_mylar_components.py', 'test_pack_intake.py', 'test_database_transactions.py', 'test_catalog_volumes.py', 'test_story_arc_search.py', 'test_release_calendar.py', 'test_file_matching.py', 'test_tagger_handoff.py', 'test_tagger_backend.py'):
        arguments = [sys.executable, str(FIXES / test)]
        if test not in ('test_cache_admission.py', 'test_cache_policy.py', 'test_cache_transfer.py', 'test_cache_providers.py', 'test_cache_ddl.py'):
            arguments.append(str(source))
        subprocess.run(arguments, check=True)
    for test in ('test_identity_admission_scaling.py', 'test_identity_tagger.py', 'test_identity_historical_callers.py', 'test_identity_maintenance.py', 'test_identity_filesystem.py', 'test_release_naming.py', 'test_publication_rename.py', 'test_publication_conversion.py', 'test_publication_reconcile.py', 'test_publication_lineage.py', 'test_publication_derivative.py', 'test_reviewed_derivative.py', 'test_combined_publication.py', 'test_combined_cleanup.py', 'test_closed_supplement.py', 'test_worker_reports.py', 'test_publication_maintenance.py', 'test_file_identity.py', 'test_cooldown_health.py', 'test_workflow_store.py', 'test_workflow.py', 'test_workflow_nzb.py', 'test_pack_records.py', 'test_pack_bindings.py', 'test_pack_catalog.py', 'test_catalog_maintenance.py', 'test_queue_schedule.py', 'test_import_problem_actions.py', 'test_activity_ui.py', 'test_post_processing_ui.py', 'test_tagger_runtime.py', 'test_tagger_metadata.py', 'test_tagger_enrichment.py', 'test_tagger_archive.py', 'test_tagger_adapter.py', 'test_tagger_nfs.py', 'test_tagger_volume_cache.py', 'test_tagger_lookup.py', 'test_tagger_service.py', 'test_media_writer.py', 'test_native_writers.py', 'test_tagger_staging.py', 'test_tagger_initial_admission.py', 'test_tagger_native.py', 'test_converted_tagging.py', 'test_converted_catalog.py', 'test_library_metadata.py', 'test_metadata_repair.py', 'test_ddl_transport.py', 'test_ddl_failover.py', 'test_getcomics_compat.py', 'test_ddl_failover_native.py', 'test_comic_format_preference.py', 'test_publication_api.py', 'test_publication_startup.py'):
        if test in OWNING_SUITES:
            continue
        subprocess.run([sys.executable, str(FIXES / test)], check=True,env=dict(os.environ,MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable, str(FIXES / 'test_queue_admission.py')], check=True,
                   env=dict(os.environ, MYLAR_SEARCH_QUEUE_SOURCE=str(source/'queues/search.py')))
    subprocess.run([sys.executable, str(FIXES / 'test_writer_turn.py')], check=True)
    environment = dict(os.environ, MYLAR_WORKFLOW_SOURCE=str(source), PYTHONDONTWRITEBYTECODE='1')
    with ThreadPoolExecutor(max_workers=OWNING_WORKERS) as executor:
        futures = [(test, executor.submit(owning_suite, test, environment)) for test in selected_owning_suites(PHASE)]
        results = []
        for test, future in futures:
            try:
                results.append((test, future.result(), None))
            except Exception as error:
                results.append((test, None, error))
    # Await and report every child before admitting the subsequent package gates.
    for test, result, error in results:
        print('Owning image suite: ' + test, flush=True)
        if error is not None:
            print(type(error).__name__ + ': ' + str(error), flush=True)
        else:
            print(result.stdout, end='', flush=True)
    for test, result, error in results:
        if error is not None:
            raise error
        if result.returncode:
            raise subprocess.CalledProcessError(result.returncode, [sys.executable, str(FIXES / test)])
    # Prospective cohort and scoped host-tool controls remain separate from
    # installed identity proof and from parent/lifecycle operational acceptance.
    subprocess.run([sys.executable, '-B', str(FIXES / 'run_publication_reader_controls.py')], check=True)
    subprocess.run([sys.executable, '-I', '-B', str(FIXES / 'verify_publication_reader_cohort.py')], check=True)
    # Import the full patched package: native Mylar owns queue_schedule as a
    # function used to start and stop worker pools. Both upstream and built
    # image verification must exercise this same freshly patched source.
    subprocess.run([sys.executable, str(FIXES / 'test_publication_native.py')], check=True, env=dict(os.environ, MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable, str(FIXES / 'test_config_retention.py')], check=True, env=dict(os.environ, MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable,str(FIXES/'test_publication_rescan.py')],check=True,
                   env=dict(os.environ,MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable,str(FIXES/'test_publication_mutation.py')],check=True,
                   env=dict(os.environ,MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable,str(FIXES/'test_weekly_identity.py')],check=True,
                   env=dict(os.environ,MYLAR_WORKFLOW_SOURCE=str(source)))
    subprocess.run([sys.executable, str(FIXES / 'test_tagger_legacy.py')],check=True)
    subprocess.run([sys.executable, '-B', str(FIXES / 'test_publication_archive_installation.py')], check=True, env=environment)
    subprocess.run([sys.executable, '-c', "from pathlib import Path; import mylar; from mylar import publication_archive_history as h, publication_archive_owned as o; assert Path(h.__file__) == Path(mylar.__path__[0])/'publication_archive_history.py'; assert h.o is o; assert all(callable(getattr(h,n,None)) for n in ('initialize','prepared','executed','observe_terminal','status','record_vectors'))"], check=True, env=dict(os.environ, PYTHONPATH=str(source.parent) + ':/app/mylar3:/app/mylar3/lib'))
    subprocess.run([sys.executable, '-B', '-c', "from mylar import publication_archive_layout as layout, publication_archive_derivative as derivative, publication_archive_repair as repair, publication_archive_diagnostics as diagnostics; assert callable(layout.layout); assert callable(derivative.independent); assert callable(repair.classify); assert callable(repair.dispatch); assert callable(diagnostics.diagnose); assert callable(diagnostics.public_summary); assert callable(diagnostics.display)"], check=True, env=dict(os.environ, PYTHONPATH=str(source.parent) + ':/app/mylar3:/app/mylar3/lib'))
    subprocess.run([sys.executable, '-c', "import mylar; from mylar import publication_api, publication_native, publication_tagging_recovery, worker_handoff, api, ddl_schedule, tagger_service, tagger_lookup, tagger_nfs, tagger_pack, pack_bindings, library_metadata, metadata_repair; assert callable(publication_tagging_recovery.Completion); assert callable(publication_native.require); from mylar import ordinary_import_history, ordinary_import_continuity, processing_guard; assert ordinary_import_continuity.__name__=='mylar.ordinary_import_continuity'; assert ordinary_import_continuity.__file__==mylar.__path__[0]+'/ordinary_import_continuity.py'; assert callable(ordinary_import_continuity.confirmed); assert callable(ordinary_import_continuity.capture); assert callable(ordinary_import_continuity.complete); assert callable(ordinary_import_history.confirmed_ddl); assert ordinary_import_history.__name__=='mylar.ordinary_import_history'; assert ordinary_import_history.__file__==mylar.__path__[0]+'/ordinary_import_history.py'; assert processing_guard.import_success.__module__=='mylar.processing_guard'; assert callable(processing_guard.import_success); assert callable(processing_guard.defer_import_cleanup); assert callable(worker_handoff.admit); assert callable(publication_api.execute); assert callable(api.Api._publicationControl); assert callable(library_metadata.poll); assert callable(metadata_repair.prepare); assert callable(tagger_nfs.Publisher); assert callable(tagger_pack.Publisher); assert callable(pack_bindings.finalize); assert callable(tagger_service.Service); assert callable(tagger_lookup.lookup); assert callable(mylar.queue_schedule); assert callable(ddl_schedule.take); assert callable(ddl_schedule.positions)"], check=True, env=dict(os.environ, PYTHONPATH=str(source.parent) + ':/app/mylar3:/app/mylar3/lib'))
    subprocess.run([sys.executable, '-c', "from mylar import api, combined_publication, combined_cleanup, publication_conversion, publication_reconcile, publication_lineage, publication_derivative, publication_transaction, library_metadata; assert callable(api.Api._combinedPublication); assert callable(api.Api._commitConvertedArchive); assert callable(api.Api._convertedArchiveStatus); assert callable(combined_publication.execute); assert callable(combined_publication.preview); assert callable(combined_cleanup.clean); assert callable(publication_reconcile.commit); assert callable(publication_lineage.prepare); assert callable(publication_derivative.publish); assert callable(library_metadata.reviewed_derivative); assert callable(api.Api._commitReviewedDerivative); assert callable(api.Api._reviewedDerivativeStatus); assert callable(api.Api._commitRetainedRepeat); assert callable(api.Api._retainedRepeatStatus); assert callable(publication_conversion.commit); assert callable(publication_conversion.status); assert callable(publication_transaction.closed_supplement)"], check=True, env=dict(os.environ, PYTHONPATH=str(source.parent) + ':/app/mylar3:/app/mylar3/lib'))
subprocess.run([sys.executable, str(FIXES / 'test_failed_downloads.py')], check=True)

if Path('/opt/comictagger/bin/python').exists():
    subprocess.run(['/opt/comictagger/bin/python', str(FIXES / 'test_modern_tagger.py')], check=True)
else:
    print('Source-only base gate: isolated modern runtime is not installed')

if Path('/opt/ddl-transport/bin/python').exists():
    subprocess.run(['/opt/ddl-transport/bin/python', str(FIXES / 'evaluate_ddl_streaming.py')], check=True, timeout=15)

if PHASE == 'all':
    print('Candidate image passed the isolated Mylar reliability gate')
else:
    print('Remaining reliability phase passed; separate tagging proof and aggregate gate still required')
