import importlib.util
import hashlib
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('stage', Path(__file__).with_name('stage-infisical-secret.py'))
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class SecretFileTests(unittest.TestCase):
    def test_exact_bytes_permissions_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'key'
            stage.write_secret(path, 'fixture_$value#quoted')
            self.assertEqual(path.read_bytes(), b'fixture_$value#quoted')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                stage.write_secret(path, 'replacement')
            self.assertEqual(path.read_bytes(), b'fixture_$value#quoted')

    def test_fingerprint_refuses_changed_key(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stage.write_secret(root / 'key', 'fixture')
            stage.write_secret(root / 'fingerprint', hashlib.sha256(b'fixture').hexdigest())
            stage.check_secret(root / 'key', root / 'fingerprint')
            (root / 'key').write_text('changed')
            with self.assertRaises(ValueError):
                stage.check_secret(root / 'key', root / 'fingerprint')

    def test_invalid_values_and_nonprivate_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in ['', 'line\nbreak', 'carriage\rreturn', 'zero\x00byte']:
                with self.assertRaises(ValueError):
                    stage.write_secret(root / 'key', value)
            root.chmod(0o755)
            with self.assertRaises(ValueError):
                stage.write_secret(root / 'key', 'fixture')


if __name__ == '__main__':
    unittest.main()
