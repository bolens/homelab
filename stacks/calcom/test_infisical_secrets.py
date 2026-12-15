import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('stager', Path(__file__).with_name('stage-infisical-secrets.py'))
stager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stager)
APPLICATION_ALLOWED, APPLICATION_REQUIRED = stager.ALLOWED, stager.REQUIRED
stager.ALLOWED = stager.REQUIRED = frozenset({'PASSWORD'})


class CacheTests(unittest.TestCase):
    def test_native_compose_preserves_literal_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for index, value in enumerate(['dollar$VALUE', 'double$$literal', 'quote\'and"double', r'back\slash\end', 'colon:= spaces #!', 'utf8-é']):
                cache = root / ('cache' + str(index) + '.env')
                stager.write_cache(cache, {'PASSWORD': value})
                source = root / 'compose.yml'
                source.write_text('services:\n  app:\n    image: scratch\n    env_file:\n      - ' + cache.name + '\n    environment:\n      INTERPOLATED: ${PASSWORD}\n')
                r = subprocess.run(['docker', 'compose', '--env-file', str(cache), '-f', str(source), 'config', '--format', 'json'], capture_output=True, check=True, env={'PATH': os.environ['PATH'], 'HOME': folder}, timeout=30)
                env = json.loads(r.stdout)['services']['app']['environment']
                # Compose's canonical model escapes each dollar for later container creation.
                self.assertEqual(env['PASSWORD'], value.replace('$', '$$'))
                self.assertEqual(env['INTERPOLATED'], value.replace('$', '$$'))
                self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError):
                    stager.write_cache(cache, {'PASSWORD': 'replacement'})

    def test_offline_guard_rejects_changes_and_shadowing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cache, fingerprint, inputs = root / 'cache', root / 'hash', root / 'stack.env'
            stager.write_cache(cache, {'PASSWORD': 'literal'})
            fingerprint.write_text(hashlib.sha256(cache.read_bytes()).hexdigest())
            fingerprint.chmod(0o600)
            stager.check_cache(cache, fingerprint)
            inputs.write_text('export PASSWORD=\n')
            with self.assertRaises(ValueError):
                stager.check_cache(cache, fingerprint, [inputs])
            cache.write_text('PASSWORD=changed\n')
            with self.assertRaises(ValueError):
                stager.check_cache(cache, fingerprint)

    def test_unsafe_files_and_values_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for values in [{'PASSWORD': ''}, {'PASSWORD': 'two\nlines'}, {'OTHER': 'value'}]:
                with self.assertRaises(ValueError):
                    stager.write_cache(root / 'cache', values)
            root.chmod(0o755)
            with self.assertRaises(ValueError):
                stager.write_cache(root / 'cache', {'PASSWORD': 'value'})


    def test_public_override_keeps_credentials_and_nonsecret_settings(self):
        stack = Path(__file__).parent
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / 'stacks' / stack.name
            target.mkdir(parents=True)
            cache = target / 'secrets'
            cache.mkdir(mode=0o700)
            for leaf in ['docker-compose.yml', 'docker-compose.infisical.yml', 'homelab-entrypoint.sh']:
                if (stack / leaf).exists():
                    shutil.copy2(stack / leaf, target / leaf)
            values = {key: 'fixture$literal#value' for key in APPLICATION_REQUIRED}
            old_allowed, old_required = stager.ALLOWED, stager.REQUIRED
            try:
                stager.ALLOWED, stager.REQUIRED = APPLICATION_ALLOWED, APPLICATION_REQUIRED
                stager.write_cache(cache / 'infisical.env', values)
            finally:
                stager.ALLOWED, stager.REQUIRED = old_allowed, old_required
            source = (stack / 'stack.env.example').read_text().splitlines()
            (target / 'stack.env').write_text('\n'.join(line for line in source if line.split('=', 1)[0] not in APPLICATION_ALLOWED) + '\n')
            args = ['docker', 'compose', '--project-directory', str(target), '--env-file', str(cache / 'infisical.env'), '--env-file', str(target / 'stack.env'), '-f', str(target / 'docker-compose.yml'), '-f', str(target / 'docker-compose.infisical.yml'), 'config', '--format', 'json']
            result = subprocess.run(args, capture_output=True, check=True, timeout=30, env={'PATH': os.environ['PATH'], 'HOME': folder})
            model = json.loads(result.stdout)
            for service in [stack.name, stack.name + '-db']:
                env = model['services'][service]['environment']
                for key, value in values.items():
                    self.assertEqual(env[key], value.replace('$', '$$'))
            self.assertNotIn('ports', model['services'][stack.name])


if __name__ == '__main__':
    unittest.main()
