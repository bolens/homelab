"""Genuine fixture factories; no service, lifecycle or publication acceptance."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import comic_archive_appdata_observation as observation
import comic_reader_restore_projection as projection
import test_reader_restore_projection as fixture


class ReaderFacts(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.ReaderProjection('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.view = self.fixture.bind()
        self.factory = self.fixture.case.module
        self.backup = self.fixture.backup
        self.value = self.bind()

    def bind(self):
        return observation.bind_reader_backup(self.factory, self.backup, projection, self.view)

    def test_reader_only_facts_do_not_export_other_roles_or_recovery_credentials(self):
        facts = self.value.reader_facts()
        self.assertEqual(facts['kind'], 'archive-reader-restic-facts-v2')
        self.assertEqual(set(facts['databases']), {'config:database.sqlite', 'config:tasks.sqlite'})
        self.assertEqual(facts['source_root'], str(self.fixture.case.root / 'reader_config'))
        self.assertEqual(facts['restore_root'], str(self.fixture.case.root / 'recovery/restore/reader_config'))
        self.assertFalse(facts['backup_authority'])
        self.assertFalse(facts['lifecycle_authority'])
        self.assertFalse(facts['publication_acceptance'])
        text = json.dumps(facts)
        self.assertNotIn('worker_configuration', text)
        self.assertNotIn('native_config', text)
        self.assertNotIn('snapshot_path', text)
        self.assertEqual(len(facts['snapshot_binding_sha256']), 64)

    def test_current_pairs_retain_original_factory_source_identities(self):
        facts = self.value.reader_facts()
        records = {row['path']: row for row in facts['source_records'] if row['kind'] == 'file'}
        root = Path(facts['source_root'])
        self.assertEqual(set(facts['current_pairs']), set(projection.DATABASES))
        for database, pair in facts['current_pairs'].items():
            self.assertIn('', pair)
            self.assertEqual('-wal' in pair, '-shm' in pair)
            for suffix, ref in pair.items():
                row = records[database + suffix]
                self.assertEqual(ref, dict(path=str(root / row['path']),
                    signature9=list(row['stamp']), sha256=row['sha256']))

    def test_returned_current_pairs_cannot_replace_original_source_proofs(self):
        original = self.value.reader_facts()
        changed = self.value.reader_facts()
        changed['current_pairs']['database.sqlite']['']['signature9'][1] += 1
        self.assertEqual(self.value.reader_facts(), original)

    def test_restored_pairs_retain_actual_projection_leaf_identities(self):
        facts = self.value.reader_facts()
        original = projection._original(self.view)
        leaves = {name: (path, stamp, digest) for name, path, _, stamp, digest in original[10]}
        self.assertEqual(set(facts['restore_pairs']), set(projection.DATABASES))
        for database, pair in facts['restore_pairs'].items():
            self.assertIn('', pair)
            self.assertEqual('-wal' in pair, '-shm' in pair)
            for suffix, ref in pair.items():
                path, stamp, digest = leaves[database + suffix]
                self.assertEqual(ref, dict(path=str(path), signature9=list(stamp), sha256=digest))

    def test_returned_restored_pairs_cannot_replace_original_leaf_proofs(self):
        facts = self.value.reader_facts()
        original = self.value.reader_facts()
        facts['restore_pairs']['database.sqlite']['']['signature9'][1] += 1
        self.assertEqual(self.value.reader_facts(), original)

    def test_returned_dictionary_cannot_change_original_facts(self):
        original = self.value.reader_facts()
        changed = self.value.reader_facts()
        changed['databases'].clear()
        changed['restore_root'] = '/foreign'
        self.assertEqual(self.value.reader_facts(), original)

    def test_receipts_and_direct_construction_cannot_mint_the_object(self):
        with self.assertRaises(observation.Held):
            observation.ArchiveReaderBackup()
        with self.assertRaises(observation.Held):
            observation.bind_reader_backup(self.factory, {}, projection, self.view)

    def test_equal_cloned_registry_row_is_not_original(self):
        original = observation._BINDINGS[self.value]
        observation._BINDINGS[self.value] = tuple(list(original))
        with self.assertRaisesRegex(observation.Held, 'original-registry'):
            self.value.close()

    def test_reader_source_replacement_refuses_even_with_identical_bytes(self):
        path = self.fixture.case.root / 'reader_config/database.sqlite'
        original = path.read_bytes()
        path.rename(path.with_name('retained-original.sqlite'))
        path.write_bytes(original)
        with self.assertRaises(ValueError):
            self.value.close()

    def test_native_changes_require_independent_owning_preservation(self):
        path = self.fixture.case.root / 'native_config/new-native-successor'
        path.write_bytes(b'new state is not accepted by this Reader-only mechanism')
        self.assertFalse(self.value.close()['native_worker_preservation'])
        with self.assertRaises(ValueError):
            self.backup.close()

    def test_late_decoder_replacement_cannot_redirect_facts(self):
        with patch.object(observation.json, 'loads', lambda *a, **k: {'restore_root': '/foreign'}):
            with self.assertRaises(observation.Held):
                self.value.reader_facts()

    def test_direct_tail_catches_restore_drift_after_semantic_closer(self):
        real = projection.ReaderRestoreProjection.close
        target = self.fixture.case.root / 'recovery/restore/reader_config/database.sqlite'
        armed = []
        def late(view):
            result = real(view)
            if armed:
                target.write_bytes(b'changed after semantic close')
            return result
        with patch.object(projection.ReaderRestoreProjection, 'close', late):
            value = self.bind()
            armed.append(True)
            with self.assertRaisesRegex(observation.Held, 'immutable-descriptor-tail'):
                value.close()

    def test_root_vectors_retain_actual_restore_and_separate_skeleton(self):
        descriptors, namespaces = self.value.immutable_vectors()
        paths = {path for path, *_ in descriptors}
        restored = self.fixture.case.root / 'recovery/restore/reader_config'
        self.assertIn(str(restored), paths)
        self.assertIn(str(self.fixture.output), paths)
        self.assertNotEqual(os.stat(restored).st_ino, os.stat(self.fixture.output).st_ino)
        self.assertIn((str(self.fixture.output), tuple(sorted(projection.DATABASES))), namespaces)

    def test_fixed_two_database_policy_cannot_be_reduced_before_binding(self):
        with patch.object(observation, 'DATABASES', ('database.sqlite',)):
            with self.assertRaisesRegex(observation.Held, 'fixed-reader-policy'):
                self.bind()

    def test_callback_cannot_change_the_captured_database_policy(self):
        real = self.factory._original
        def late(*args, **kwargs):
            result = real(*args, **kwargs)
            observation.DATABASES = ('database.sqlite',)
            return result
        with patch.object(observation, 'DATABASES', observation.DATABASES), \
                patch.object(self.factory, '_original', late):
            with self.assertRaises(observation.Held):
                self.bind()

    def test_callback_cannot_seed_a_new_kernel_baseline(self):
        real_original = self.factory._original
        real_listdir = observation.os.listdir
        def substitute(*args, **kwargs):
            return real_listdir(*args, **kwargs)
        def late(*args, **kwargs):
            result = real_original(*args, **kwargs)
            observation.os.listdir = substitute
            return result
        with patch.object(observation.os, 'listdir', real_listdir), \
                patch.object(self.factory, '_original', late):
            with self.assertRaisesRegex(observation.Held, 'original-entry-definitions'):
                self.bind()


if __name__ == '__main__':
    unittest.main()
