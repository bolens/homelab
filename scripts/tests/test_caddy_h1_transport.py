"""The HTTP/1 helper must preserve deliberate TLS and HTTP/2 transports."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('caddy_h1', ROOT / 'scripts/patch-caddy-h1-transport.py')
PATCH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCH)


class TransportTests(unittest.TestCase):
    def test_explicit_protocols_are_not_overridden(self):
        blocks = [
            'reverse_proxy @grpc h2c://backend:80 {\n}\n',
            'reverse_proxy @private https://backend:443 {\n}\n',
            'reverse_proxy backend:80 {\n transport http {\n  versions h2c\n }\n}\n',
            'reverse_proxy backend:80 {\n transport http {\n  versions 2 1.1\n }\n}\n',
            'reverse_proxy backend:443 {\n transport http {\n  tls\n }\n}\n',
        ]
        for block in blocks:
            with self.subTest(block=block):
                self.assertEqual(PATCH.patch_braced_block(block), (block, False))
        self.assertIsNone(PATCH.patch_braceless_line('reverse_proxy @grpc h2c://backend:80'))
        self.assertIsNone(PATCH.patch_braceless_line('reverse_proxy @private https://backend:443'))

    def test_unspecified_plain_http_is_patched_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'Caddyfile'
            path.write_text('example.test {\n reverse_proxy backend:80\n}\n')
            self.assertTrue(PATCH.process_file(path))
            self.assertIn('versions 1.1', path.read_text())
            self.assertFalse(PATCH.process_file(path))

    def test_netbird_grpc_keeps_h2c(self):
        source = (ROOT / 'stacks/netbird/caddy_snippet.conf.example').read_text()
        grpc = source.split('reverse_proxy @grpc h2c://', 1)[1].split('@backend', 1)[0]
        self.assertIn('versions h2c', grpc)
        self.assertNotIn('versions 1.1', grpc)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'netbird.conf'
            path.write_text(source)
            self.assertFalse(PATCH.process_file(path))
            self.assertEqual(path.read_text(), source)


if __name__ == '__main__':
    unittest.main()
