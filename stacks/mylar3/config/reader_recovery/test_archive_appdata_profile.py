"""Pure proposals cannot supply runtime, original-file or backup authority."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import comic_archive_appdata_profile as profile


class Profile(unittest.TestCase):
    def setUp(self):
        self.native = b'[General]\nplaceholder=true\n'
        self.worker = json.dumps(dict(state='/state', mylar=dict(config_dir='/mylar'),
                                      writer_state='/mylar/media-writer')).encode()
        def ref(path, raw):
            return dict(path=path, sha256=hashlib.sha256(raw).hexdigest(),
                        signature9=[1, 2, len(raw), 3, 4, 0o100600, 1000, 1000, 1])
        self.plan = dict(native=dict(data='/config/mylar'), appdata_backup=dict(version=2,
            kind='archive-root-restic-appdata-v2', native_config_ref=ref('/native/mylar/config.ini', self.native),
            worker_config_ref=ref('/external/settings.zip', self.worker)))
        mount = lambda source, child: dict(Type='bind', Source=source, Destination=child, RW=True)
        self.rows = dict(held_native=dict(Mounts=[mount('/native', '/config')]),
            reader=dict(Mounts=[mount('/reader', '/config')]),
            held_worker=dict(Config=dict(Entrypoint=['python3', '/app/normalize.py'], Cmd=[]),
                Path='python3', Args=['/app/normalize.py'], Mounts=[mount('/worker', '/state'),
                mount('/native/mylar', '/mylar'), mount('/external/settings.zip', '/config/normalizer.json')]))

    def derive(self):
        return profile.derive(self.plan, self.rows, self.native, self.worker)

    def test_derived_original_roles_and_external_ref_without_filesystem_access(self):
        with patch.object(os, 'lstat', side_effect=AssertionError('unexpected filesystem call')), \
                patch.object(Path, 'resolve', side_effect=AssertionError('unexpected resolve')):
            result = self.derive()
        self.assertEqual([scope['root'] for scope in result['scopes']], ['/native', '/worker', '/reader'])
        self.assertEqual(result['scopes'][0]['databases'], ['mylar/mylar.db', 'mylar/workflow.sqlite'])
        self.assertEqual(result['external_configuration'], self.plan['appdata_backup']['worker_config_ref'])
        self.assertIsNot(result['external_configuration'], self.plan['appdata_backup']['worker_config_ref'])
        self.assertFalse(result['backup_authority'])
        self.assertFalse(result['lifecycle_authority'])

    def test_worker_commands_on_the_default_configuration(self):
        for command in (None, [], ['--once'], ['--packs-only']):
            row = copy.deepcopy(self.rows['held_worker'])
            row['Config']['Cmd'] = command
            row['Args'] = ['/app/normalize.py'] + (command or [])
            with self.subTest(command=command):
                self.assertEqual(profile.worker_config_path(row),
                                 profile.host(row['Mounts'], '/config/normalizer.json'))
        # The effective arguments must still agree with a null command.
        row['Config']['Cmd'] = None
        with self.assertRaisesRegex(profile.Held, 'effective-worker-command'):
            profile.worker_config_path(row)

    def test_inspected_effective_command_must_join_entrypoint_and_arguments(self):
        worker = self.rows['held_worker']
        for changes in (dict(Path='/other/python'), dict(Args=['/other/normalize.py']),
                        dict(Config=dict(Entrypoint=['sh'], Cmd=[])),
                        dict(Config=dict(Entrypoint=['python3', '/app/normalize.py'], Cmd=['--interval', '20']))):
            original = copy.deepcopy(worker)
            worker.update(changes)
            with self.subTest(changes=changes), self.assertRaises(profile.Held):
                self.derive()
            worker.clear()
            worker.update(original)

    def test_explicit_original_config_argument_requires_the_same_mapped_host_ref(self):
        worker = self.rows['held_worker']
        worker['Config']['Cmd'] = ['--config', '/chosen.json']
        worker['Args'] = ['/app/normalize.py', '--config', '/chosen.json']
        worker['Mounts'].append(dict(Type='bind', Source='/external/settings.zip', Destination='/chosen.json', RW=False))
        self.derive()
        worker['Mounts'][-1]['Source'] = '/other/settings.json'
        with self.assertRaisesRegex(profile.Held, 'original-worker-configuration'):
            self.derive()

    def test_nested_mounts_in_every_application_tree_hold(self):
        for role, child in (('held_native', '/config/external'), ('reader', '/config/external'),
                            ('held_worker', '/state/external')):
            mounts = self.rows[role]['Mounts']
            mounts.append(dict(Type='bind', Source='/external', Destination=child, RW=False))
            with self.subTest(role=role), self.assertRaisesRegex(profile.Held, 'nested-application-mount'):
                self.derive()
            mounts.pop()

    def test_changed_config_bytes_or_uncovered_Native_ref_hold(self):
        with self.assertRaisesRegex(profile.Held, 'original-config-bytes'):
            profile.derive(self.plan, self.rows, b'[changed]\n', self.worker)
        self.plan['appdata_backup']['native_config_ref']['path'] = '/external/config.ini'
        with self.assertRaisesRegex(profile.Held, 'covered-native-configuration'):
            self.derive()

    def test_wrong_shared_writer_binding_or_overlapping_state_roots_hold(self):
        self.rows['held_worker']['Mounts'][1]['Source'] = '/other-native/mylar'
        with self.assertRaisesRegex(profile.Held, 'shared-native-binding'):
            self.derive()
        self.rows['held_worker']['Mounts'][1]['Source'] = '/native/mylar'
        self.rows['reader']['Mounts'][0]['Source'] = '/native'
        with self.assertRaisesRegex(profile.Held, 'independent-state-roots'):
            self.derive()

    def selection(self):
        source = Path(__file__).parents[1] / 'standalone_launch_host/comic_appdata_restic_primitives.py'
        spec = importlib.util.spec_from_file_location('archive_profile_actual_primitives', source)
        primitive = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(primitive)
        original = (tuple((ref['path'], tuple(ref['signature9']))
                          for key, ref in self.plan['appdata_backup'].items() if key.endswith('_ref')), (), ())
        return primitive, original

    def test_actual_selection_includes_covered_config_and_exact_external_file(self):
        primitive, original = self.selection()
        profile.require_selected_configurations(self.plan, self.derive(), original, primitive,
            self.native, self.worker, deadline=time.monotonic() + 10)

    def test_covered_JSON_with_media_suffix_is_not_covered_by_actual_selection(self):
        ref = self.plan['appdata_backup']['worker_config_ref']
        ref['path'] = '/worker/settings.zip'
        self.rows['held_worker']['Mounts'][2]['Source'] = ref['path']
        derived = self.derive()
        self.assertIsNone(derived['external_configuration'])
        primitive, original = self.selection()
        with self.assertRaisesRegex(profile.Held, 'excluded-configuration'):
            profile.require_selected_configurations(self.plan, derived, original, primitive,
                self.native, self.worker, deadline=time.monotonic() + 10)

    def test_same_bytes_do_not_substitute_for_original_configuration_frame(self):
        primitive, original = self.selection()
        rows = list(original[0])
        changed = list(rows[0][1])
        changed[1] += 1
        rows[0] = (rows[0][0], tuple(changed))
        with self.assertRaisesRegex(profile.Held, 'original-configuration-frame'):
            profile.require_selected_configurations(self.plan, self.derive(), (tuple(rows), (), ()), primitive,
                self.native, self.worker, deadline=time.monotonic() + 10)


if __name__ == '__main__':
    unittest.main()
