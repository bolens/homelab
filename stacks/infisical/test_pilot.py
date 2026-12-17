"""Secret delivery and stack contract checks with synthetic inputs only."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
STACK = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('pilot', STACK / 'stage-convertx-secret.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class Response(io.BytesIO):
    status = 200


class FakeAPI:
    def __init__(self, value='a' * 40):
        self.value = value
        self.requests = []

    def open(self, req, timeout):
        self.requests.append(req)
        data = {'accessToken': 'synthetic-token'} if len(self.requests) == 1 else {
            'secret': {'secretKey': 'JWT_SECRET', 'secretValue': self.value}}
        return Response(json.dumps(data).encode())


class PilotTests(unittest.TestCase):
    def config(self):
        return dict(url='https://secrets.example.com', project_id='pilot', environment='prod',
                    secret_path='/', client_id='fixture', client_secret='fixture')

    def test_fetch_reads_exactly_one_secret(self):
        api = FakeAPI('a' * 32 + '$#"\'\\=')
        value = pilot.fetch_secret(self.config(), api)
        self.assertEqual(value, api.value)
        self.assertEqual(len(api.requests), 2)
        for request in api.requests:
            self.assertEqual(request.get_header('User-agent'),
                             'homelab-infisical-secret-delivery/1.0')
        self.assertIn('/api/v3/secrets/raw/JWT_SECRET?', api.requests[1].full_url)
        self.assertEqual(api.requests[1].get_header('Authorization'), 'Bearer synthetic-token')

    def test_rejects_missing_short_and_multiline_secret(self):
        for value in [None, '', 'short', 'a' * 40 + '\nINJECT=bad', 'a' * 40 + '\x00', ' ' + 'a' * 40]:
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                pilot.fetch_secret(self.config(), FakeAPI(value))

    def test_private_candidate_preserves_raw_value_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as raw:
            p = Path(raw) / 'candidate'
            secret = 'a' * 32 + '$#"\'\\='
            pilot.write_candidate(p, secret)
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertEqual(p.read_text(), 'JWT_SECRET=' + secret + '\n')
            with self.assertRaises(FileExistsError):
                pilot.write_candidate(p, 'b' * 40)
            self.assertEqual(p.read_text(), 'JWT_SECRET=' + secret + '\n')
            q = Path(raw) / 'symlink'
            q.symlink_to(p)
            with self.assertRaises(FileExistsError):
                pilot.write_candidate(q, 'b' * 40)

    def test_credentials_require_private_regular_file_and_https(self):
        with tempfile.TemporaryDirectory() as raw:
            p = Path(raw) / 'credentials.json'
            p.write_text(json.dumps(self.config()))
            p.chmod(0o600)
            self.assertEqual(pilot.load_config(p)['environment'], 'prod')
            p.chmod(0o644)
            with self.assertRaises(ValueError):
                pilot.load_config(p)
            p.chmod(0o600)
            for origin in ['http://example.com', 'https://user:pass@example.com',
                           'https://example.com/path', 'https://example.com?token=x']:
                cfg = self.config(); cfg['url'] = origin
                p.write_text(json.dumps(cfg))
                with self.assertRaises(ValueError):
                    pilot.load_config(p)

    def test_redirect_is_refused(self):
        with self.assertRaises(ValueError):
            pilot.RefuseRedirect().redirect_request(None, None, 302, '', {}, 'https://other.example')

    def test_preparation_is_idempotent_and_private(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            stack = root / 'stacks/infisical'
            stack.mkdir(parents=True)
            (root / 'scripts').mkdir()
            shutil.copy2(ROOT / 'scripts/prepare-stack-lib.sh', root / 'scripts')
            for name in ['prepare-stack.sh', 'stack.env.example', 'caddy_snippet.conf.example']:
                shutil.copy2(STACK / name, stack / name)
            bindir = root / 'bin'; bindir.mkdir()
            docker = bindir / 'docker'
            docker.write_text('#!/bin/sh\nexit 1\n'); docker.chmod(0o755)
            env = {'PATH': str(bindir) + ':/usr/bin:/bin', 'HOME': str(root)}
            run = lambda: subprocess.run(['bash', str(stack / 'prepare-stack.sh')], env=env,
                                         capture_output=True, text=True, check=True)
            run()
            original = 'AUTH_SECRET=fixture-preserved\nENCRYPTION_KEY=fixture-preserved\n'
            (stack / 'stack.env').write_text(original)
            (stack / 'caddy_snippet.conf').write_text('# operator config\n')
            output = run().stdout
            self.assertNotIn('fixture-preserved', output)
            self.assertEqual((stack / 'stack.env').read_text(), original)
            self.assertEqual((stack / '.env').read_text(), original)
            self.assertEqual((stack / 'caddy_snippet.conf').read_text(), '# operator config\n')
            for name in ['stack.env', '.env']:
                self.assertEqual((stack / name).stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(shutil.which('docker'), 'Docker Compose unavailable')
    def test_smtp_override_and_database_secret_isolation(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for name in ['docker-compose.yml', 'docker-compose.smtp-ca.yml']:
                shutil.copy2(STACK / name, root / name)
            (root / 'stack.env').write_text('')
            (root / 'relay.crt').write_text('synthetic certificate path fixture')
            env = {
                'PATH': os.environ['PATH'], 'HOME': str(root),
                'ENCRYPTION_KEY': 'a' * 32, 'AUTH_SECRET': 'b' * 40,
                'DB_CONNECTION_URI': 'postgres://fixture:fixture@db/fixture',
                'SITE_URL': 'https://infisical.example.com', 'POSTGRES_PASSWORD': 'fixture',
                'SMTP_CERT_HOST': 'smtp.example.com', 'SMTP_RELAY_ADDRESS': '192.0.2.1',
                'SMTP_CA_CERT_PATH': str(root / 'relay.crt')}
            args = ['docker', 'compose', '--env-file', str(root / 'stack.env'),
                    '-f', str(root / 'docker-compose.yml'),
                    '-f', str(root / 'docker-compose.smtp-ca.yml'),
                    'config', '--format', 'json']
            result = subprocess.run(args, env=env, capture_output=True, text=True, check=True)
            model = json.loads(result.stdout)
            app = model['services']['infisical']
            self.assertEqual(app['environment']['SMTP_HOST'], 'smtp.example.com')
            self.assertNotIn('NODE_TLS_REJECT_UNAUTHORIZED', app['environment'])
            self.assertEqual(app['environment']['NODE_EXTRA_CA_CERTS'], '/run/smtp-ca/relay.crt')
            self.assertEqual(app['extra_hosts'], ['smtp.example.com=192.0.2.1'])
            self.assertTrue(app['volumes'][0]['read_only'])
            self.assertFalse(app['volumes'][0]['bind'].get('create_host_path', False))
            self.assertEqual(set(model['services']['db']['environment']),
                             {'POSTGRES_USER', 'POSTGRES_DB', 'POSTGRES_PASSWORD', 'PGDATA'})
            del env['SMTP_CA_CERT_PATH']
            result = subprocess.run(args, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('SMTP_CA_CERT_PATH', result.stderr)

    @unittest.skipUnless(shutil.which('docker'), 'Docker Compose unavailable')
    def test_real_compose_raw_override_and_required_inputs(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            stack = root / 'stacks/convertx'; stack.mkdir(parents=True)
            for name in ['docker-compose.yml', 'docker-compose.infisical.yml', 'stack.env.example']:
                shutil.copy2(ROOT / 'stacks/convertx' / name, stack / name)
            (stack / 'stack.env').write_text('JWT_SECRET=old-fixture\n')
            # Synthetic placeholder, not a credential: it checks that Compose
            # preserves quoting and escapes dollar signs from a raw env file.
            escaping_fixture = 'a' * 32 + '$#"\'\\='
            (stack / 'infisical.env').write_text('JWT_SECRET=' + escaping_fixture + '\n')
            env = {'PATH': os.environ['PATH'], 'HOME': str(root)}
            args = ['docker', 'compose', '--env-file', str(stack / 'stack.env'), '-f',
                    str(stack / 'docker-compose.yml'), '-f', str(stack / 'docker-compose.infisical.yml'),
                    'config', '--format', 'json']
            result = subprocess.run(args, env=env, capture_output=True, text=True, check=True)
            model = json.loads(result.stdout)
            # Compose escapes dollar signs when serializing a reusable config.
            self.assertEqual(model['services']['convertx']['environment']['JWT_SECRET'], escaping_fixture.replace('$', '$$'))
            inf = root / 'stacks/infisical'; inf.mkdir()
            shutil.copy2(STACK / 'docker-compose.yml', inf)
            (inf / 'stack.env').write_text('')
            args = ['docker', 'compose', '--env-file', str(inf / 'stack.env'), '-f',
                    str(inf / 'docker-compose.yml'), 'config', '--quiet']
            result = subprocess.run(args, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('ENCRYPTION_KEY', result.stderr)


if __name__ == '__main__':
    unittest.main()
