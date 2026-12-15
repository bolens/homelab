import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('stager', Path(__file__).with_name('stage-infisical-secrets.py'))
stager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stager)
APPLICATION_ALLOWED, APPLICATION_REQUIRED = stager.ALLOWED, stager.REQUIRED
stager.ALLOWED = stager.REQUIRED = frozenset({'PASSWORD'})


class CacheTests(unittest.TestCase):
    def test_optional_environment_credentials_require_a_complete_pair(self):
        old_allowed, old_required = stager.ALLOWED, stager.REQUIRED
        try:
            stager.ALLOWED, stager.REQUIRED = APPLICATION_ALLOWED, APPLICATION_REQUIRED
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                stager.write_cache(root / 'empty.env', {})
                self.assertEqual((root / 'empty.env').read_bytes(), b'')
                for key in APPLICATION_ALLOWED:
                    with self.assertRaises(ValueError):
                        stager.write_cache(root / 'incomplete.env', {key: 'fixture'})
                stager.write_cache(root / 'paired.env', {key: 'fixture' for key in APPLICATION_ALLOWED})
        finally:
            stager.ALLOWED, stager.REQUIRED = old_allowed, old_required

    def test_native_recovery_fields_are_not_delivered_as_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / 'cache.env'
            rows = [{'key': 'PASSWORD', 'value': 'integration-value'},
                    {'key': 'NAVIDROME_NATIVE_JWT_SECRET', 'value': 'native-signing-value'}]
            result = subprocess.CompletedProcess([], 0, json.dumps(rows).encode(), b'')
            args = ['stage', '--domain=https://secrets.example.com', '--project-id=fixture', '--output=' + str(output)]
            with mock.patch('sys.argv', args), mock.patch.object(stager.subprocess, 'run', return_value=result):
                self.assertEqual(stager.main(), 0)
            self.assertEqual(output.read_text(), 'PASSWORD="integration-value"\n')

    def test_preparation_preserves_inputs_and_refuses_missing_music(self):
        stack = Path(__file__).parent
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / 'stacks' / 'navidrome'
            target.mkdir(parents=True)
            (root / 'scripts').mkdir()
            shutil.copy2(stack.parents[1] / 'scripts' / 'prepare-stack-lib.sh', root / 'scripts')
            for name in ['prepare-stack.sh', 'stack.env.example', 'caddy_snippet.conf.example']:
                shutil.copy2(stack / name, target / name)
            music = root / 'music'
            music.mkdir()
            original = 'NAVIDROME_MUSIC_PATH=' + str(music) + '\nND_LASTFM_ENABLED=true\n'
            (target / 'stack.env').write_text(original)
            (target / 'caddy_snippet.conf').write_text('operator-owned ingress\n')
            binary = root / 'bin'
            binary.mkdir()
            (binary / 'docker').write_text('#!/bin/sh\n[ "$1 $2" = "network inspect" ]\n')
            (binary / 'docker').chmod(0o755)
            env = {'PATH': str(binary) + ':' + os.environ['PATH'], 'HOME': folder}
            for _ in range(2):
                subprocess.run(['bash', str(target / 'prepare-stack.sh')], env=env, capture_output=True, check=True)
                self.assertEqual((target / 'stack.env').read_text(), original)
                self.assertEqual((target / 'caddy_snippet.conf').read_text(), 'operator-owned ingress\n')
            music.rmdir()
            result = subprocess.run(['bash', str(target / 'prepare-stack.sh')], env=env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(music.exists())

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
            for leaf in ['docker-compose.yml', 'docker-compose.infisical.yml', 'docker-compose.remote.yml']:
                if (stack / leaf).exists():
                    shutil.copy2(stack / leaf, target / leaf)
            values = {key: 'fixture$literal#value' for key in APPLICATION_ALLOWED}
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
            for service in [stack.name]:
                env = model['services'][service]['environment']
                for key, value in values.items():
                    self.assertEqual(env[key], value.replace('$', '$$'))
            self.assertNotIn('ports', model['services'][stack.name])
            with (target / 'stack.env').open('a') as stream:
                stream.write('NAVIDROME_TRANSPORT_IP=192.0.2.10\n')
            remote_args = args[:-3] + ['-f', str(target / 'docker-compose.remote.yml')] + args[-3:]
            result = subprocess.run(remote_args, capture_output=True, check=True, timeout=30, env={'PATH': os.environ['PATH'], 'HOME': folder})
            remote = json.loads(result.stdout)['services'][stack.name]
            self.assertEqual(remote['ports'][0]['host_ip'], '192.0.2.10')
            self.assertEqual(remote['ports'][0]['target'], 4533)
            expected_env = dict(model['services'][stack.name]['environment'], NAVIDROME_TRANSPORT_IP='192.0.2.10')
            self.assertEqual(remote['environment'], expected_env)


if __name__ == '__main__':
    unittest.main()
