"""copyparty stack: no published surface, runtime-only credentials, safe preparation."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / 'stacks/copyparty'


class CopypartyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compose = yaml.safe_load((STACK / 'docker-compose.yml').read_text())
        cls.service = compose['services']['copyparty']
        cls.override = yaml.safe_load((STACK / 'docker-compose.infisical.yml').read_text())

    def test_image_is_pinned_and_nothing_is_published(self):
        self.assertRegex(self.service['image'], r'^copyparty/ac:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$')
        for key in ('ports', 'privileged', 'network_mode', 'devices', 'cap_add'):
            self.assertNotIn(key, self.service)
        self.assertEqual(self.service['networks'], ['ingress-public'])
        self.assertEqual(self.service['cap_drop'], ['ALL'])
        self.assertIn('no-new-privileges:true', self.service['security_opt'])

    def test_credentials_are_runtime_placeholders_only(self):
        self.assertEqual(self.service['command'], [
            '-a', '$${COPYPARTY_ADMIN_USER}:$${COPYPARTY_ADMIN_PASSWORD}',
            '-v', '/w::rwmda,$${COPYPARTY_ADMIN_USER}',
        ])
        self.assertNotIn('COPYPARTY_ADMIN_PASSWORD', self.service['environment'])
        assignments = [line for line in (STACK / 'stack.env.example').read_text().splitlines()
                       if line.strip() and not line.lstrip().startswith('#')]
        self.assertFalse([line for line in assignments if line.startswith('COPYPARTY_ADMIN_PASSWORD')])
        self.assertEqual(self.override['services']['copyparty']['env_file'], ['./secrets/infisical.env'])

    def test_entrypoint_refuses_missing_or_empty_password_then_runs_upstream(self):
        entrypoint = self.service['entrypoint']
        self.assertEqual(entrypoint[:2], ['/bin/ash', '-c'])
        self.assertIn('[ -n "$${COPYPARTY_ADMIN_PASSWORD:-}" ] ||', entrypoint[2])
        self.assertTrue(entrypoint[2].endswith('exec /bin/ash /z/cpp.sh -c /z/initcfg "$$@"'))

    def test_settings_require_usernames_and_trust_only_private_proxies(self):
        settings = (STACK / 'copyparty.conf.example').read_text()
        for line in ('  usernames\n', '  xff-hdr: x-real-ip\n', '  xff-src: lan\n', '  rproxy: 1\n', '  hist: /cfg/hists\n'):
            self.assertIn(line, settings)
        for listener in ('ftp', 'sftp', 'smb', 'tftp'):
            self.assertNotRegex(settings, rf'(?m)^\s*{listener}[:\s]')

    def test_every_caddy_site_overwrites_x_real_ip(self):
        snippet = (STACK / 'caddy_snippet.conf.example').read_text()
        self.assertEqual(snippet.count('reverse_proxy copyparty:3923'), snippet.count('header_up X-Real-IP'))
        self.assertIn('header_up X-Real-IP {http.request.header.Cf-Connecting-IP}', snippet)

    def test_private_files_are_ignored(self):
        for path in ('stacks/copyparty/copyparty.conf', 'stacks/copyparty/secrets/infisical.env',
                     'stacks/copyparty/stack.env', 'stacks/copyparty/caddy_snippet.conf'):
            result = subprocess.run(['git', 'check-ignore', '-q', '--no-index', path], cwd=ROOT)
            self.assertEqual(result.returncode, 0, path)

    def test_staging_helper_accepts_only_the_password(self):
        helper = (ROOT / 'scripts/stage-infisical-stack-env.py').read_text()
        self.assertIn('"copyparty": {"COPYPARTY_ADMIN_PASSWORD"},', helper)

    def test_preparation_preserves_files_and_refuses_missing_data_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'scripts').mkdir()
            shutil.copy2(ROOT / 'scripts/prepare-stack-lib.sh', root / 'scripts')
            target = root / 'stacks/copyparty'
            target.mkdir(parents=True)
            for name in ('prepare-stack.sh', 'stack.env.example', 'caddy_snippet.conf.example', 'copyparty.conf.example'):
                shutil.copy2(STACK / name, target / name)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            docker = bin_dir / 'docker'
            docker.write_text('#!/bin/sh\nexit 1\n')
            docker.chmod(0o755)
            env = {**os.environ, 'PATH': f'{bin_dir}:{os.environ["PATH"]}'}
            missing = root / 'missing-share'
            first = subprocess.run(['bash', str(target / 'prepare-stack.sh')], env=env, capture_output=True, text=True)
            self.assertNotEqual(first.returncode, 0)
            self.assertFalse(Path('/path/to/files').exists())

            share = root / 'share'
            share.mkdir()
            stack_env = (target / 'stack.env').read_text().replace('/path/to/files', str(share))
            (target / 'stack.env').write_text(stack_env + '# operator note\n')
            (target / 'copyparty.conf').write_text('[global]\n  operator-setting\n')
            subprocess.run(['bash', str(target / 'prepare-stack.sh')], env=env, check=True, capture_output=True)
            self.assertIn('# operator note', (target / 'stack.env').read_text())
            self.assertEqual((target / 'copyparty.conf').read_text(), '[global]\n  operator-setting\n')
            self.assertEqual((target / '.env').read_text(), (target / 'stack.env').read_text())
            self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()
