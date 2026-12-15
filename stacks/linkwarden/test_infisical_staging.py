import base64
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('linkwarden_staging', Path(__file__).with_name('stage-infisical-secrets.py'))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class StagingTest(unittest.TestCase):
    def test_preserves_whitespace_and_literal_compose_characters(self):
        values = {'NEXTAUTH_SECRET': "  literal$#'\\value   ", 'POSTGRES_PASSWORD': ' password ',
                  'MEILI_MASTER_KEY': 'fixture-key', 'DATABASE_URL': 'postgresql://fixture:password@postgres/postgres'}
        rows = [{'key': k + '_BASE64' if k in ('NEXTAUTH_SECRET', 'POSTGRES_PASSWORD') else k,
                 'value': base64.b64encode(v.encode()).decode() if k in ('NEXTAUTH_SECRET', 'POSTGRES_PASSWORD') else v}
                for k, v in values.items()]
        with tempfile.TemporaryDirectory() as directory:
            stack = Path(directory) / 'stacks/linkwarden'
            stack.mkdir(parents=True, mode=0o700)
            args = SimpleNamespace(output=stack / 'infisical.env', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                self.assertEqual(args.output.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)
            for name in ('docker-compose.yml', 'docker-compose.infisical.yml'):
                shutil.copyfile(Path(__file__).with_name(name), stack / name)
            (stack / 'stack.env').write_text('NEXTAUTH_URL=https://linkwarden.example.com/api/v1/auth\n')
            command = ['docker', 'compose', '--env-file', str(args.output), '--env-file', str(stack / 'stack.env'),
                       '-f', str(stack / 'docker-compose.yml'), '-f', str(stack / 'docker-compose.infisical.yml'),
                       'config', '--format', 'json']
            result = subprocess.run(command, capture_output=True, env={'PATH': os.environ['PATH']}, check=True)
            services = json.loads(result.stdout)['services']
            self.assertEqual(services['postgres']['environment']['POSTGRES_PASSWORD'], values['POSTGRES_PASSWORD'])
            for key in ('NEXTAUTH_SECRET', 'MEILI_MASTER_KEY', 'DATABASE_URL'):
                # Rendered Compose output escapes dollars for a safe subsequent render.
                self.assertEqual(services['linkwarden']['environment'][key], values[key].replace('$', '$$'))

    def test_invalid_export_leaves_output_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(output=Path(directory) / 'cache', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            cases = [[], [{'key': k, 'value': 'bad base64'} for k in STAGING.KEYS]]
            for rows in cases:
                with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                    with self.assertRaises(ValueError):
                        STAGING.stage(args)
                self.assertFalse(args.output.exists())


if __name__ == '__main__':
    unittest.main()
