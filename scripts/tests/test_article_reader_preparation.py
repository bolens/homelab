"""Exercise isolated preparation, raw secret delivery and missing-file refusal."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ArticleReaderPreparationTests(unittest.TestCase):
    def fixture(self, root, name):
        target = root / 'stacks' / name
        target.mkdir(parents=True)
        for filename in ('prepare-stack.sh', 'docker-compose.yml', 'stack.env.example',
                         'stack.env.secrets.example', 'caddy_snippet.conf.example',
                         'ruleset.yaml.example'):
            source = ROOT / 'stacks' / name / filename
            if source.exists():
                shutil.copy2(source, target / filename)
        (root / 'scripts').mkdir(exist_ok=True)
        shutil.copy2(ROOT / 'scripts/prepare-stack-lib.sh', root / 'scripts')
        return target

    def test_repeated_preparation_preserves_operator_files_without_lifecycle(self):
        for name in ('ladder', 'marreta'):
            with self.subTest(stack=name), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                target = self.fixture(root, name)
                tools = root / 'bin'
                tools.mkdir()
                stub = tools / 'docker'
                stub.write_text('#!/bin/sh\ncase "$*" in\n'
                                'info|"network inspect "*) exit 0 ;;\n'
                                '*) echo "unexpected Docker mutation" >&2; exit 99 ;;\nesac\n')
                stub.chmod(0o755)
                env = {'PATH': str(tools) + ':/usr/bin:/bin', 'HOME': str(root), 'LC_ALL': 'C'}
                subprocess.run(['bash', str(target / 'prepare-stack.sh')],
                               env=env, check=True, capture_output=True)
                names = ['stack.env', 'caddy_snippet.conf']
                names.append('ruleset.yaml' if name == 'ladder' else 'stack.env.secrets')
                for filename in names:
                    with (target / filename).open('a') as stream:
                        stream.write('\n# operator-preservation-marker\n')
                if name == 'marreta':
                    self.assertEqual((target / 'stack.env.secrets').stat().st_mode & 0o777, 0o600)
                before = {filename: (target / filename).read_bytes() for filename in names}
                result = subprocess.run(['bash', str(target / 'prepare-stack.sh')],
                                        env=env, check=True, capture_output=True)
                self.assertEqual(before, {f: (target / f).read_bytes() for f in names})
                self.assertEqual((target / '.env').read_bytes(), (target / 'stack.env').read_bytes())
                self.assertNotIn(b'operator-preservation-marker', result.stdout)

    @unittest.skipUnless(shutil.which('docker'), 'Docker Compose CLI unavailable')
    def test_exact_compose_inputs_preserve_raw_secret_and_refuse_missing_file(self):
        for name in ('ladder', 'marreta'):
            with self.subTest(stack=name), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                target = self.fixture(root, name)
                shutil.copy2(target / 'stack.env.example', target / 'stack.env')
                env = {'PATH': os.environ['PATH'], 'HOME': str(root), 'LC_ALL': 'C'}
                args = ['docker', 'compose', '--project-directory', str(target),
                        '--env-file', str(target / 'stack.env'), '-f', str(target / 'docker-compose.yml'),
                        'config', '--format', 'json']
                if name == 'marreta':
                    missing = subprocess.run(args, env=env, capture_output=True)
                    self.assertNotEqual(missing.returncode, 0)
                    self.assertIn(b'stack.env.secrets', missing.stderr)
                    key = 'base64:' + base64.b64encode(bytes(range(32))).decode()
                    synthetic_value = 'synthetic-$value#with"quotes'
                    (target / 'stack.env.secrets').write_text(
                        'APP_KEY=' + key + '\nADMIN_PASSWORD=' + synthetic_value + '\n')
                else:
                    shutil.copy2(target / 'ruleset.yaml.example', target / 'ruleset.yaml')
                result = subprocess.run(args, env=env, capture_output=True, check=True)
                model = json.loads(result.stdout)
                self.assertTrue(all(not service.get('ports')
                                    for service in model['services'].values()))
                if name == 'marreta':
                    # Compose serializes literal dollars as $$ for a reusable rendered model.
                    self.assertEqual(model['services']['marreta']['environment']['ADMIN_PASSWORD'],
                                     synthetic_value.replace('$', '$$'))
                    self.assertEqual(model['services']['marreta']['environment']['APP_KEY'], key)
                    self.assertEqual(set(model['services']['marreta-browser']['networks']), {'browser'})
                else:
                    volume = model['services']['ladder']['volumes'][0]
                    self.assertTrue(volume['read_only'])
                    self.assertFalse(volume['bind']['create_host_path'])
                    self.assertEqual(model['services']['ladder']['environment']['FLARESOLVERR_HOST'],
                                     'http://flaresolverr:8191')


if __name__ == '__main__':
    unittest.main()
