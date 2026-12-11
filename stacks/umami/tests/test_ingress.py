"""Exercise the public example with native Caddy and an isolated fake upstream."""
import http.server
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

STACK = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@unittest.skipUnless(shutil.which('caddy'), 'native Caddy unavailable')
class Ingress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seen = []
        class Backend(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get('Content-Length', '0')))
                cls.seen.append(dict(self.headers))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{}')
            do_OPTIONS = do_POST
            do_GET = do_POST
            def log_message(self, *_):
                pass
        cls.backend = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Backend)
        threading.Thread(target=cls.backend.serve_forever, daemon=True).start()
        cls.port = free_port()
        cls.temp = tempfile.TemporaryDirectory()
        config = (STACK / 'caddy-public.conf.example').read_text()
        config = config.replace('ANALYTICS_HOST', f'127.0.0.1:{cls.port}')
        config = config.replace('SITE_HOST', 'example.invalid')
        config = config.replace('umami:3000', f'127.0.0.1:{cls.backend.server_port}')
        path = Path(cls.temp.name) / 'Caddyfile'
        path.write_text('{\n admin off\n auto_https off\n}\n' + config)
        cls.log = open(Path(cls.temp.name) / 'caddy.log', 'w+')
        cls.process = subprocess.Popen(['caddy', 'run', '--config', str(path), '--adapter', 'caddyfile'], stdout=cls.log, stderr=cls.log)
        for _ in range(100):
            if cls.process.poll() is not None:
                cls.log.seek(0)
                raise AssertionError(cls.log.read())
            try:
                with socket.create_connection(('127.0.0.1', cls.port), timeout=.1):
                    return
            except OSError:
                time.sleep(.05)
        raise AssertionError('Caddy readiness timed out')

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=10)
        cls.backend.shutdown()
        cls.backend.server_close()
        cls.log.close()
        cls.temp.cleanup()

    def request(self, method='POST', origin='https://example.invalid', path='/api/send'):
        req = urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', method=method,
            data=b'{}' if method == 'POST' else None,
            headers={'Origin': origin, 'Cookie': 'synthetic=private', 'Authorization': 'Bearer synthetic',
                     'Cf-Connecting-Ip': '192.0.2.42', 'Cf-IpCountry': 'US', 'Cf-IpCity': 'Synthetic', 'Cf-Region-Code': 'CO'})
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status
        except urllib.error.HTTPError as error:
            code = error.code
            error.close()
            return code

    def test_allowed_origins_and_preflight(self):
        for origin in ['https://example.invalid', 'https://www.example.invalid']:
            self.assertEqual(self.request(origin=origin), 200)
            self.assertEqual(self.request('OPTIONS', origin), 200)

    def test_wrong_origins_and_methods(self):
        for origin in ['https://evil.invalid', 'null', 'https://example.invalid.evil.invalid', 'http://example.invalid', '']:
            self.assertEqual(self.request(origin=origin), 403)
        self.assertEqual(self.request('GET'), 405)

    def test_no_credential_or_city_forwarding(self):
        self.assertEqual(self.request(), 200)
        headers = {key.lower(): value for key, value in self.seen[-1].items()}
        for key in ['cookie', 'authorization', 'cf-ipcity', 'cf-region-code']:
            self.assertNotIn(key, headers)
        self.assertEqual(headers['cf-ipcountry'], 'XX')
        self.assertEqual(headers['cf-connecting-ip'], '192.0.2.42')

    def test_no_public_shares_or_auxiliary_collectors(self):
        for path in ['/share', '/share/synthetic', '/api/share/synthetic', '/mcp', '/api/record', '/api/replay/synthetic', '/api/heatmap']:
            self.assertEqual(self.request('GET', path=path), 404)


if __name__ == '__main__':
    unittest.main()
