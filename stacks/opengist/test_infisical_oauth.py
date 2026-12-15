import base64
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('opengist_oauth_staging', Path(__file__).with_name('stage-infisical-oauth.py'))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class OAuthStagingTest(unittest.TestCase):
    def test_stages_provider_secrets_without_binary_key(self):
        rows = [{'key': 'OPENGIST_SECRET_KEY_BASE64', 'value': base64.b64encode(bytes(32)).decode()},
                {'key': 'OG_OIDC_SECRET', 'value': "literal$#'\\value"},
                {'key': 'OG_GITEA_SECRET', 'value': 'fixture-gitea'}]
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(output=Path(directory) / 'oauth.env', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                self.assertEqual(args.output.stat().st_mode & 0o777, 0o600)
                self.assertEqual(args.output.read_text(), "OG_GITEA_SECRET=fixture-gitea\nOG_OIDC_SECRET=literal$#'\\value\n")
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)

    def test_missing_key_or_multiline_secret_leaves_no_file(self):
        cases = [[{'key': 'OG_OIDC_SECRET', 'value': 'fixture'}],
                 [{'key': 'OPENGIST_SECRET_KEY_BASE64', 'value': 'fixture'},
                  {'key': 'OG_OIDC_SECRET', 'value': 'bad\nvalue'}]]
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(output=Path(directory) / 'oauth.env', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            for rows in cases:
                with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                    with self.assertRaises(ValueError):
                        STAGING.stage(args)
                self.assertFalse(args.output.exists())


if __name__ == '__main__':
    unittest.main()
