import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('seerr_staging', Path(__file__).with_name('stage-infisical-secrets.py'))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class SecretCacheTest(unittest.TestCase):
    def test_cache_preserves_values_and_checks_settings_without_mutation(self):
        values = {key: " literal$#'\\value " for key in STAGING.PATHS}
        settings = {'unrelated': {'setting': 'preserved'}, 'radarr': [{}], 'sonarr': [{}]}
        for key, path in STAGING.PATHS.items():
            target = settings
            for segment in path[:-1]:
                target = target[segment] if isinstance(target, list) else target.setdefault(segment, {})
            target[path[-1]] = values[key]
        before = json.dumps(settings, sort_keys=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            args = SimpleNamespace(output=root / 'cache.json', profile=None,
                                   domain='https://secrets.example.com', project_id='fixture')
            rows = [{'key': k, 'value': v} for k, v in values.items()]
            with patch.object(STAGING.subprocess, 'run', return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)
            self.assertEqual(args.output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(args.output.read_text()), values)
            STAGING.check_settings(values, settings)
            self.assertEqual(json.dumps(settings, sort_keys=True), before)
            settings['sessionSecret'] = 'changed-by-operator'
            with self.assertRaises(ValueError):
                STAGING.check_settings(values, settings)
            self.assertEqual(settings['sessionSecret'], 'changed-by-operator')

    def test_missing_or_unknown_keys_refused(self):
        for values in [{}, {'UNEXPECTED': 'fixture'},
                       {k: 'bad\nvalue' for k in STAGING.REQUIRED}]:
            with self.assertRaises(ValueError):
                STAGING.validate(values)


if __name__ == '__main__':
    unittest.main()
