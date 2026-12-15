import base64
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('adguard_auth', Path(__file__).with_name('stage-infisical-auth.py'))
AUTH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUTH)


class AuthCacheTest(unittest.TestCase):
    def test_role_bound_cache_preserves_bcrypt_and_never_changes_config(self):
        fragment = b'users:\n  - name: fixture-admin\n    password: $2y$10$' + b'a' * 53 + b'\n'
        config = b'http:\n  address: 0.0.0.0:80\n' + fragment + b'auth_attempts: 5\n'
        rows = [{'key': key, 'value': base64.b64encode(fragment).decode()} for key in AUTH.KEYS.values()]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            settings = root / 'AdGuardHome.yaml'
            settings.write_bytes(config)
            args = SimpleNamespace(output=root / 'cache.json', role='primary', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            with patch.object(AUTH.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                AUTH.stage(args)
                with self.assertRaises(FileExistsError):
                    AUTH.stage(args)
            self.assertEqual(args.output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(AUTH.read_cache(args.output, 'primary'), fragment)
            AUTH.check(args.output, settings, 'primary')
            self.assertEqual(settings.read_bytes(), config)
            with self.assertRaises(ValueError):
                AUTH.check(args.output, settings, 'secondary')
            settings.write_bytes(config.replace(b'a' * 53, b'b' * 53))
            with self.assertRaises(ValueError):
                AUTH.check(args.output, settings, 'primary')
            self.assertIn(b'b' * 53, settings.read_bytes())

    def test_rejects_duplicate_sections_and_invalid_exports(self):
        with self.assertRaises(ValueError):
            AUTH.users_fragment(b'users: []\nusers: []\n')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            args = SimpleNamespace(output=root / 'cache', role='primary', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            for rows in [[], [{'key': key, 'value': 'not base64!'} for key in AUTH.KEYS.values()]]:
                with patch.object(AUTH.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                    with self.assertRaises(ValueError):
                        AUTH.stage(args)
                self.assertFalse(args.output.exists())


if __name__ == '__main__':
    unittest.main()
