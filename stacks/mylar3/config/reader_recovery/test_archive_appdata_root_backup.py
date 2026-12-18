"""Root-owned app-only Restic backup in the archive Parent (spec 023 T034).

The transport, restore projection and Reader binder have their own suites.
These tests cover the Parent's ordering, binding and closure duties with
recording stand-ins for those reviewed modules.
"""
import copy
import os
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comic_reader_lifecycle_parent as p  # noqa: E402

BINDING = {'container_id': 'r' * 64, 'mounts': {'/cache': '/srv/restic/cache', '/repository': '/srv/restic/repo'}}
FACTS = {'version': 2, 'kind': 'archive-reader-restic-facts-v2', 'restore_root': '/op-appdata/restore/reader_config'}


class View:
    def __init__(self, log, skeleton):
        self.log = log; self.skeleton = str(skeleton); self.released = False; self.closes = 0

    def mounts(self):
        self.closes += 1
        return ({'host': self.skeleton, 'child': '/_reader_restored_v2', 'write': False},
                {'host': '/op-appdata/restore/reader_config/database.sqlite',
                 'child': '/_reader_restored_v2/database.sqlite', 'write': False})

    def child(self, host):
        return '/_reader_restored_v2' if host in (self.skeleton, FACTS['restore_root']) else None

    def host(self, child):
        return self.skeleton if child == '/_reader_restored_v2' else None

    def original_host(self, host):
        return FACTS['restore_root'] if host == self.skeleton else host

    def release(self):
        self.log.append('release'); self.released = True


class Reader:
    def __init__(self, log):
        self.log = log

    def reader_facts(self):
        return copy.deepcopy(FACTS)

    def close(self):
        self.log.append('reader-close')

    def immutable_vectors(self):
        # As the real binder: nine-field file stamps, five-field directory stamps.
        return ((('/srv/restic/repo/data/ab/snapshot', 3, [1, 2, 3, 4, 5, 6, 7, 8, 1]),
                 ('/srv/restic/repo', 4, (1, 9, 0o40700, 0, 0)),
                 ('/op-appdata', 5, (1, 10, 0o40700, 0, 0))),
                (('/op-appdata/restore/reader_config', ('tasks.sqlite', 'database.sqlite')),))


class Modules:
    """Recording stand-ins for the five reviewed Restic sources."""
    def __init__(self, log, *, binding=BINDING, fail=None):
        self.log = log; self.fail = fail
        pack = types.SimpleNamespace(_OBS={})
        def copy_and_verify(scopes, out, primitive_path, primitive_sha, **kwargs):
            log.append('copy'); self.copy_args = (scopes, out, primitive_path, primitive_sha, kwargs)
            if fail == 'copy':raise p.Held('backup-original-Restic-owner')
            Path(out).mkdir(mode=0o700)
            backup = object(); pack._OBS[backup] = {'restic': {'binding': copy.deepcopy(binding), 'snapshot_id': 's' * 64,
                                                               'artifact_sha256': 'f' * 64}, 'source': 'pack-frame'}
            return backup
        pack.copy_and_verify = copy_and_verify
        profile = types.SimpleNamespace(
            derive=lambda plan, baselines, native, worker: dict(
                scopes=[{'role': 'native_config', 'root': '/n', 'databases': ['mylar.db']}],
                external_configuration=None),
            require_selected_configurations=self.selected)
        primitive = types.SimpleNamespace(appdata_restic_profile=lambda *, deadline: copy.deepcopy(BINDING))
        def bind_reader_restore(factory, backup, output, *, mounts, uid, gid):
            log.append('project'); self.restore_mounts = mounts
            Path(output).mkdir(mode=0o500)
            return View(log, output)
        projection = types.SimpleNamespace(bind_reader_restore=bind_reader_restore)
        observation = types.SimpleNamespace(bind_reader_backup=lambda factory, backup, projection, view: Reader(log))
        self.value = {'comic_archive_appdata_profile.py': profile, 'comic_retained_pack_backup.py': pack,
                      'comic_appdata_restic_primitives.py': primitive,
                      'comic_reader_restore_projection.py': projection,
                      'comic_archive_appdata_observation.py': observation}

    def selected(self, plan, derived, original, primitive, native, worker, *, deadline):
        self.log.append(('selected', original if isinstance(original, str) else 'lstat-frame'))


class RootBackup(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix='appdata-root-'))
        self.addCleanup(lambda: __import__('shutil').rmtree(self.base, ignore_errors=True))
        os.chmod(self.base, 0o700)
        self.op = self.base / 'op'; self.op.mkdir()
        self.log = []
        self.owner = self.make()

    def make(self, **kwargs):
        owner = object.__new__(p.LifecycleParent)
        log = self.log; owner.op = self.op; owner.deadline = time.monotonic() + 30
        native = self.base / 'config.ini'; native.write_bytes(b'[General]\n')
        worker = self.base / 'worker.json'; worker.write_bytes(b'{}')
        owner.plan = {'mounts': [{'host': str(self.base / 'library'), 'child': '/library', 'write': True},
                                 {'host': '/srv/reader', 'child': '/config', 'write': False}],
                      'appdata_backup': {'native_config_ref': {'path': str(native)},
                                         'worker_config_ref': {'path': str(worker)}}}
        owner.baselines = {}
        owner.generated = {}
        owner.native_pause = lambda: log.append('pause')
        owner.native_release = lambda: log.append('release-pause')
        owner.continuous = lambda: log.append('continuous')
        owner.appdata_configurations = lambda: (b'[General]\n', b'{}')
        def emit(name, document):
            log.append(('emit', name)); ref = {'path': str(self.op / name), 'sha256': 'e' * 64, 'signature9': [0] * 9}
            owner.generated[str(self.op / name)] = ref; return ref
        owner.emit = emit
        self.modules = Modules(log, **kwargs)
        p._APPDATA[owner] = dict(refs={'comic_appdata_restic_primitives.py': {'path': '/src/prim.py', 'sha256': 'b' * 64}},
                                 modules=self.modules.value)
        return owner

    def test_preflight_binds_owner_and_checks_selection_before_stop(self):
        self.owner.appdata_preflight()
        state = p._APPDATA[self.owner]
        self.assertEqual(state['binding'], BINDING)
        self.assertEqual(self.log, [('selected', 'lstat-frame')])
        with self.assertRaisesRegex(p.Held, 'appdata-preflight-once'):
            self.owner.appdata_preflight()

    def test_backup_pauses_native_only_around_the_snapshot(self):
        self.owner.appdata_preflight(); self.log.clear()
        backup = self.owner.appdata_backup()
        self.assertEqual(self.log[:6], ['pause', 'copy', ('selected', 'pack-frame'), 'continuous', 'release-pause', 'project'])
        self.assertEqual(backup, {'manifest': self.owner.generated[str(self.op / 'appdata-reader-facts.json')],
                                  'restore_root': FACTS['restore_root']})
        scopes, out, primitive_path, primitive_sha, kwargs = self.modules.copy_args
        self.assertEqual((out, primitive_path, primitive_sha), (self.base / 'op-appdata', '/src/prim.py', 'b' * 64))
        self.assertEqual((kwargs['restic_appdata'], kwargs['external_configuration']), (True, None))
        self.assertIsNotNone(p.appdata_paths(self.owner))

    def test_failed_backup_still_releases_the_owned_pause(self):
        self.owner = self.make(fail='copy'); self.owner.appdata_preflight(); self.log.clear()
        with self.assertRaisesRegex(p.Held, 'backup-original-Restic-owner'):
            self.owner.appdata_backup()
        self.assertEqual(self.log, ['pause', 'copy', 'release-pause'])
        self.assertIsNone(p.appdata_paths(self.owner))

    def test_changed_restic_owner_is_refused_and_released(self):
        self.owner = self.make(binding=dict(BINDING, container_id='x' * 64))
        self.owner.appdata_preflight(); self.log.clear()
        with self.assertRaisesRegex(p.Held, 'appdata-original-Restic-binding'):
            self.owner.appdata_backup()
        self.assertEqual(self.log[-1], 'release-pause')
        self.assertNotIn('project', self.log)

    def test_backup_requires_preflight_and_runs_once(self):
        with self.assertRaisesRegex(p.Held, 'appdata-backup-once-after-preflight'):
            self.owner.appdata_backup()
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        with self.assertRaisesRegex(p.Held, 'appdata-backup-once-after-preflight'):
            self.owner.appdata_backup()

    def test_projection_mounts_and_writable_alias_guard(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        self.assertEqual([row['write'] for row in self.modules.restore_mounts], [True])
        rows = [{'host': '/library', 'child': '/library', 'write': True}]
        mounts = self.owner.appdata_child_mounts(rows)
        self.assertEqual([row['child'] for row in mounts], ['/library', '/_reader_restored_v2', '/_reader_restored_v2/database.sqlite'])
        # child_phase calls the guard with each mount's effective write flag.
        for host in (str(self.base / 'op-appdata' / 'restore'), str(self.base), str(self.base / 'op-reader-restore')):
            with self.subTest(host=host), self.assertRaisesRegex(p.Held, 'appdata-no-writable-child-alias'):
                self.owner.appdata_guard_writable(host)
        self.owner.appdata_guard_writable('/library')

    def test_guard_is_inert_before_the_backup(self):
        self.owner.appdata_guard_writable(str(self.base))
        object.__new__(p.LifecycleParent).appdata_guard_writable(str(self.base))

    def test_child_phase_guards_effective_write_flags(self):
        source = Path(p.__file__).read_text()
        self.assertIn("if write:self.appdata_guard_writable(row['host'])", source)
        self.assertIn('mounts=self.appdata_child_mounts(mounts)', source)

    def test_child_mounts_unchanged_without_restic(self):
        owner = object.__new__(p.LifecycleParent)
        rows = [{'host': '/a', 'child': '/a', 'write': True}]
        self.assertIs(owner.appdata_child_mounts(rows), rows)

    def test_paths_map_the_restore_through_the_frozen_projection(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        view = p._APPDATA[self.owner]['view']; closes = view.closes
        paths = p.Paths([{'host': '/srv', 'child': '/srv', 'write': False}])
        paths.owner = self.owner
        self.assertEqual(paths.child(FACTS['restore_root']), '/_reader_restored_v2')
        skeleton = str(self.base / 'op-reader-restore')
        self.assertEqual(paths.host('/_reader_restored_v2'), skeleton)
        self.assertEqual(paths.original_host(skeleton), FACTS['restore_root'])
        leaf = '/op-appdata/restore/reader_config/database.sqlite'
        self.assertEqual(paths.child(leaf), '/_reader_restored_v2/database.sqlite')
        self.assertEqual(paths.host('/_reader_restored_v2/database.sqlite'), leaf)
        # Lookups never re-close the whole projection.
        self.assertEqual(view.closes, closes)

    def test_final_splits_file_and_directory_stamps_and_refuses_conflicts(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        files = {}; nodes = {}
        names = self.owner.appdata_final(files, nodes, (('/x', ('a',)),))
        self.assertEqual(files, {'/srv/restic/repo/data/ab/snapshot': (1, 2, 3, 4, 5, 6, 7, 8, 1)})
        self.assertEqual(nodes, {'/srv/restic/repo': (1, 9, 0o40700, 0, 0), '/op-appdata': (1, 10, 0o40700, 0, 0)})
        self.assertEqual(names, (('/x', ('a',)), ('/op-appdata/restore/reader_config', ('database.sqlite', 'tasks.sqlite'))))
        # The real final closure accepts exactly these widths.
        self.assertEqual([len(v) for v in files.values()], [9]); self.assertEqual({len(v) for v in nodes.values()}, {5})
        with self.assertRaisesRegex(p.Held, 'appdata-final-vector-conflict'):
            self.owner.appdata_final({'/srv/restic/repo/data/ab/snapshot': (0,) * 9}, {}, ())
        with self.assertRaisesRegex(p.Held, 'appdata-final-vector-conflict'):
            self.owner.appdata_final({}, {'/srv/restic/repo': (0,) * 5}, ())

    def test_cleanup_keeps_receipt_and_removes_disposable_restores(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        self.owner.appdata_cleanup()
        self.assertIn(('emit', 'appdata-receipt.json'), self.log)
        self.assertIn('release', self.log)
        self.assertFalse((self.base / 'op-appdata').exists())
        self.assertFalse((self.base / 'op-reader-restore').exists())
        self.assertTrue(self.op.exists())
        self.assertNotIn(('emit', 'appdata-cleanup-held.json'), self.log)

    def test_cleanup_failure_is_recorded_not_raised(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        p._APPDATA[self.owner]['out'] = self.base.parent / 'elsewhere'
        self.owner.appdata_cleanup()
        self.assertIn(('emit', 'appdata-cleanup-held.json'), self.log)

    def test_cleanup_never_raises_even_when_records_cannot_be_written(self):
        self.owner.appdata_preflight(); self.owner.appdata_backup()
        def expired(name, document):
            raise p.Held('parent-lifetime')
        self.owner.emit = expired
        self.owner.appdata_cleanup()
        self.assertTrue((self.base / 'op-appdata').exists())

    def test_cleanup_runs_after_complete_json(self):
        source = Path(p.__file__).read_text()
        complete = source.index("complete=self.emit('complete.json'")
        self.assertLess(complete, source.index('if restic:self.appdata_cleanup()'))

    def test_restic_sources_are_the_reviewed_five(self):
        self.assertEqual(set(p.APPDATA_HOST_SOURCE_PINS), {
            'comic_archive_appdata_profile.py', 'comic_retained_pack_backup.py',
            'comic_appdata_restic_primitives.py', 'comic_reader_restore_projection.py',
            'comic_archive_appdata_observation.py'})
        for name, sha in p.APPDATA_HOST_SOURCE_PINS.items():
            folder = HERE.parent / 'standalone_launch_host' if name == 'comic_appdata_restic_primitives.py' else HERE
            self.assertEqual(__import__('hashlib').sha256((folder / name).read_bytes()).hexdigest(), sha, name)


class Admission(unittest.TestCase):
    """admit_appdata_sources with the five real reviewed modules."""
    def setUp(self):
        guard = patch.object(p.os, 'geteuid', lambda: 0); guard.start(); self.addCleanup(guard.stop)
        # Loading uses the Parent's descriptor-checked private reader; here the
        # repository copies stand in for the root-private installation.
        loader = patch.object(p, 'pinned_module', lambda ref: self.load(ref)); loader.start(); self.addCleanup(loader.stop)
        self.owner = object.__new__(p.LifecycleParent); self.owner.nodes = {}; self.owner.files = {}
        self.refs = {}
        for name, sha in p.APPDATA_HOST_SOURCE_PINS.items():
            path = HERE / name if (HERE / name).exists() else HERE.parent / 'standalone_launch_host' / name
            self.refs[name] = {'path': str(path), 'sha256': sha, 'signature9': p.nine(path.lstat())}
        stamp = [1, 2, 10, 4, 5, 0o100600, 1000, 1000, 1]
        self.plan = {'seconds': 900, 'appdata_sources': copy.deepcopy(self.refs),
                     'appdata_backup': {'version': 2, 'kind': 'archive-root-restic-appdata-v2',
                                        'native_config_ref': {'path': '/config/config.ini', 'sha256': 'a' * 64, 'signature9': stamp},
                                        'worker_config_ref': {'path': '/state/config.json', 'sha256': 'b' * 64, 'signature9': stamp}}}

    def load(self, ref):
        import importlib.util
        spec = importlib.util.spec_from_file_location('appdata_' + Path(ref['path']).stem, ref['path'])
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

    def test_reviewed_sources_load_and_record_their_originals(self):
        self.owner.admit_appdata_sources(self.plan)
        state = p._APPDATA[self.owner]
        self.assertEqual(set(state['modules']), set(p.APPDATA_HOST_SOURCE_PINS))
        for ref in self.refs.values():
            self.assertEqual(self.owner.files[ref['path']], tuple(ref['signature9']))

    def test_changed_or_missing_source_refused(self):
        for change in ('sha', 'name', 'missing'):
            plan = copy.deepcopy(self.plan); name = 'comic_retained_pack_backup.py'
            if change == 'sha':plan['appdata_sources'][name]['sha256'] = '0' * 64
            elif change == 'name':plan['appdata_sources'][name]['path'] = '/elsewhere/other.py'
            else:del plan['appdata_sources'][name]
            with self.subTest(change=change), self.assertRaisesRegex(p.Held, 'appdata-finite-sources|appdata-reviewed-source'):
                self.fresh().admit_appdata_sources(plan)

    def test_malformed_profile_refused_by_the_real_profile(self):
        plan = copy.deepcopy(self.plan); plan['appdata_backup']['bogus'] = True
        with self.assertRaises(ValueError):
            self.owner.admit_appdata_sources(plan)

    def test_plan_longer_than_backup_custody_refused(self):
        plan = copy.deepcopy(self.plan); plan['seconds'] = 1801
        with self.assertRaisesRegex(p.Held, 'appdata-plan-within-backup-custody'):
            self.owner.admit_appdata_sources(plan)

    def test_plan_schema_admits_restic_keys_only_with_the_profile(self):
        source = Path(p.__file__).read_text()
        self.assertIn("if 'appdata_backup' in plan:base_keys|={'appdata_backup','appdata_sources'}", source)
        self.assertIn("if 'appdata_backup' in plan:self.admit_appdata_sources(plan)", source)

    def fresh(self):
        owner = object.__new__(p.LifecycleParent); owner.nodes = {}; owner.files = {}; return owner


if __name__ == '__main__':
    unittest.main()
