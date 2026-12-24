"""Genuine app restore and finite readonly projection; no Docker/live admission."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import test_pack_configuration as fixture
import comic_reader_restore_projection as projection
from appdata_cli_fixture import synthetic_cli


class ReaderProjection(unittest.TestCase):
    def setUp(self):
        self.case = fixture.PackConfiguration('runTest')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        reader = self.case.root / 'reader_config'
        for name in projection.DATABASES:
            with closing(sqlite3.connect(reader / name)) as db:
                db.execute('CREATE TABLE protected(value TEXT)')
                db.execute("INSERT INTO protected VALUES ('unchanged')")
                db.commit()
        self.backup = self.case.backup()
        self.output = self.case.root / 'reader-projection'
        self.value = None
        self.addCleanup(self.release_factory_owned)
        self.addCleanup(self.release)

    def release_factory_owned(self):
        witness = self.case.module._OBS[self.backup]['restic']
        records = [(witness['snapshot_fd'], tuple(witness['snapshot_signature9']))]
        records += [(fd, tuple(original)) for _, fd, original, _ in witness['restore_custody']]
        records += [(fd, tuple(original)) for _, fd, original in
                    (*witness['output_ancestors'], *witness['mount_custody'])]
        for descriptor, original in records:
            try:
                current = os.fstat(descriptor)
            except OSError:
                continue
            mode = original[5 if len(original) == 9 else 2]
            if ((current.st_dev, current.st_ino) == original[:2] and
                    current.st_mode & 0o170000 == mode & 0o170000):
                os.close(descriptor)

    def release(self):
        if self.value is not None and self.value in projection._BINDINGS:
            self.value.release()

    def bind(self, **options):
        self.value = projection.bind_reader_restore(self.case.module, self.backup, self.output, **options)
        return self.value

    def test_exact_reader_only_readonly_mounts_keep_original_leaf_identities(self):
        value = self.bind()
        mounts = value.mounts()
        self.assertEqual(len(mounts), 3)
        self.assertTrue(all(row['write'] is False for row in mounts))
        self.assertEqual(mounts[0], dict(host=str(self.output), child=projection.CHILD_ROOT, write=False))
        self.assertEqual({Path(row['host']).name for row in mounts[1:]}, set(projection.DATABASES))
        self.assertEqual(self.output.stat().st_mode & 0o7777, 0o500)
        for name in projection.DATABASES:
            source = self.case.root / 'recovery/restore/reader_config' / name
            child = projection.CHILD_ROOT + '/' + name
            self.assertEqual(value.child(source), child)
            self.assertEqual(value.host(child), str(source))
            self.assertEqual((self.output / name).stat().st_size, 0)
        self.assertNotEqual(self.output.stat().st_ino,
                            (self.case.root / 'recovery/restore/reader_config').stat().st_ino)
        self.assertEqual(value.original_host(self.output), str(self.case.root / 'recovery/restore/reader_config'))
        self.assertIsNone(value.child(self.case.root / 'recovery/restore/native_config'))
        self.assertIsNone(value.child(self.case.root / 'recovery/restore/worker_configuration/configuration.json'))
        self.assertIsNone(value.host(projection.CHILD_ROOT + '/not-declared.sqlite'))
        self.assertFalse(value.close()['lifecycle_authority'])

    def test_writable_alias_or_shadowed_child_target_holds_before_skeleton_creation(self):
        mounts = [dict(host=str(self.case.root), child='/_operation', write=True)]
        with self.assertRaisesRegex(projection.Held, 'writable-alias'):
            self.bind(mounts=mounts)
        self.assertFalse(self.output.exists())
        for child in ('/', projection.CHILD_ROOT, projection.CHILD_ROOT + '/overlap'):
            with self.subTest(child=child), self.assertRaisesRegex(projection.Held, 'mount-shadow'):
                self.bind(mounts=[dict(host=str(self.case.root), child=child, write=False)])
            self.assertFalse(self.output.exists())

    def test_projection_cannot_replace_any_genuine_backup_scope(self):
        self.output = self.case.root / 'recovery/new-projection'
        with self.assertRaisesRegex(projection.Held, 'outside-app-data'):
            self.bind()
        self.assertFalse(self.output.exists())

    def test_releasing_projection_retains_borrowed_restore_descriptors(self):
        value = self.bind()
        self.assertFalse(value.close()['backup_authority'])
        value.release()
        self.value = None
        self.backup.close_copies()
        with self.assertRaises(projection.Held):
            value.close()

    def test_same_bytes_replaced_source_inode_refuses(self):
        value = self.bind()
        source = self.case.root / 'recovery/restore/reader_config/database.sqlite'
        original = source.read_bytes()
        source.rename(source.with_name('retained-original.sqlite'))
        source.write_bytes(original)
        with self.assertRaises(ValueError):
            value.close()

    def test_changed_skeleton_or_extra_namespace_refuses(self):
        value = self.bind()
        self.output.chmod(0o700)
        (self.output / 'foreign-shm').write_bytes(b'foreign')
        self.output.chmod(0o500)
        with self.assertRaises(projection.Held):
            value.close()

    def test_copied_equal_registry_row_is_not_original(self):
        value = self.bind()
        original = projection._BINDINGS[value]
        projection._BINDINGS[value] = tuple(list(original))
        with self.assertRaisesRegex(projection.Held, 'original-seal'):
            value.close()
        projection._BINDINGS[value] = original

    def test_writable_restore_alias_refuses_before_projection_creation(self):
        source = self.case.root / 'recovery/restore/reader_config'
        with self.assertRaisesRegex(projection.Held, 'writable-alias'):
            self.bind(mounts=[dict(host=str(source), child='/other-restore', write=True)])
        self.assertFalse(self.output.exists())

    def test_noncanonical_source_alias_is_not_admitted(self):
        alias = self.case.root / 'restore-alias'
        alias.symlink_to(self.case.root / 'recovery/restore/reader_config', target_is_directory=True)
        with self.assertRaisesRegex(projection.Held, 'original-mount'):
            self.bind(mounts=[dict(host=str(alias), child='/other-restore', write=True)])
        self.assertFalse(self.output.exists())

    def test_physical_restore_alias_refuses_with_explicit_kernel_identity_double(self):
        alias = self.case.root / 'physical-alias'
        alias.mkdir()
        target = (self.case.root / 'recovery/restore/reader_config').stat()
        # Path.lstat reaches os.lstat only on newer Pythons, so patch the method the projection calls.
        original_lstat = Path.lstat
        def identity(path):
            result = original_lstat(path)
            if path == alias:
                fields = {name: getattr(result, name) for name in dir(result) if name.startswith('st_')}
                fields.update(st_dev=target.st_dev, st_ino=target.st_ino)
                return SimpleNamespace(**fields)
            return result
        with patch.object(Path, 'lstat', identity), self.assertRaisesRegex(projection.Held, 'physical-writable-alias'):
            self.bind(mounts=[dict(host=str(alias), child='/other-restore', write=True)])
        self.assertFalse(self.output.exists())

    def test_late_child_target_change_cannot_rebase_mounts(self):
        value = self.bind()
        with patch.object(projection, 'CHILD_ROOT', '/_operation'):
            with self.assertRaisesRegex(projection.Held, 'original-policy'):
                value.close()
            with self.assertRaises(projection.Held):
                value.mounts()

    def test_zero_WAL_and_present_companions_are_projected_as_exact_leaves(self):
        reader = self.case.root / 'reader_config'
        connections = []
        for index, name in enumerate(projection.DATABASES):
            connection = sqlite3.connect(reader / name)
            connections.append(connection)
            self.addCleanup(connection.close)
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('INSERT INTO protected VALUES (?)', ('WAL original',))
            connection.commit()
            if index == 0:
                connection.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        cli = self.case.root / 'wal-cli'
        cli.mkdir()
        with synthetic_cli(cli):
            self.backup = self.case.module.copy_and_verify(self.case.scopes, self.case.root / 'wal-recovery',
                self.case.primitive, fixture.hashlib.sha256(self.case.primitive.read_bytes()).hexdigest(),
                restic_appdata=True, external_configuration=self.case.reference)
        self.case.addCleanup(self.case.release, self.backup)
        value = self.bind()
        mounts = value.mounts()
        self.assertEqual(len(mounts), 7)
        self.assertEqual({Path(row['host']).name for row in mounts[1:]},
                         {name + suffix for name in projection.DATABASES for suffix in ('', '-wal', '-shm')})
        zero = Path(value.host(projection.CHILD_ROOT + '/database.sqlite-wal'))
        self.assertEqual(zero.stat().st_size, 0)
        self.assertTrue(all(row['write'] is False for row in mounts))


if __name__ == '__main__':
    unittest.main()
