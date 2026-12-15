"""File delivery refuses unsafe or changed credentials without disclosing values."""
import hashlib
import importlib.util
import os
import stat
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('stage', Path(__file__).with_name('stage-infisical-token.py'))
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class DeliveryTests(unittest.TestCase):
    def test_literal_value_private_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'token'
            value = 'literal-$value=with!punctuation'
            stage.write_secret(path, value)
            self.assertEqual(path.read_bytes(), value.encode())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                stage.write_secret(path, 'replacement')
            self.assertEqual(path.read_bytes(), value.encode())

    def test_offline_check_rejects_changed_value_and_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, fingerprint = root / 'token', root / 'fingerprint'
            stage.write_secret(path, 'original')
            fingerprint.write_text(hashlib.sha256(b'original').hexdigest())
            fingerprint.chmod(0o600)
            stage.check_secret(path, fingerprint)
            path.write_text('changed')
            with self.assertRaises(ValueError):
                stage.check_secret(path, fingerprint)
            link = root / 'link'
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                stage.check_secret(link, fingerprint)

    def test_unsafe_parent_and_multiline_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in ['', 'two\nlines', 'nul\x00value']:
                with self.assertRaises(ValueError):
                    stage.write_secret(root / 'token', value)
            # Add only group search to the owner-only directory.
            os.chmod(root, root.stat().st_mode | stat.S_IXGRP)
            with self.assertRaises(ValueError):
                stage.write_secret(root / 'token', 'value')
            self.assertFalse((root / 'token').exists())


if __name__ == '__main__':
    unittest.main()
