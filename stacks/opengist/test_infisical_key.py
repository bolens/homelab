import base64
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('opengist_staging', Path(__file__).with_name('stage-infisical-key.py'))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class KeyStagingTest(unittest.TestCase):
    def test_binary_roundtrip_permissions_and_refuse_overwrite(self):
        key = bytes(range(32))
        rows = [{'key': 'OG_OIDC_SECRET', 'value': 'fixture-client-secret'},
                {'key': STAGING.KEY, 'value': base64.b64encode(key).decode()}]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'candidate'
            args = SimpleNamespace(output=output, profile=None, domain='https://secrets.example.com', project_id='fixture')
            with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                self.assertEqual(output.read_bytes(), key)
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)

    def test_reject_missing_extra_invalid_and_wrong_length(self):
        row = {'key': STAGING.KEY, 'value': base64.b64encode(bytes(32)).decode()}
        for rows in [[], [row, row], [dict(row, key='OG_SECRET_KEY')],
                     [dict(row, value='not base64')],
                     [dict(row, value=base64.b64encode(bytes(31)).decode())]]:
            with self.assertRaises((ValueError, TypeError)):
                STAGING.decode_export(rows)


if __name__ == '__main__':
    unittest.main()
