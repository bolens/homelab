import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('control', Path(__file__).with_name('stage-infisical-control.py'))
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


class ControlBundleTests(unittest.TestCase):
    def test_unexpected_files_and_invalid_pem_refused(self):
        def encode(value):
            return base64.b64encode(json.dumps(value).encode()).decode()
        with self.assertRaises(ValueError):
            control.decode(encode({'../key': 'value'}))
        with self.assertRaises(ValueError):
            control.decode(encode({name: base64.b64encode(b'not a PEM').decode() for name in control.FILES}))

    def test_pair_matching_and_file_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            folder.chmod(0o700)
            for stem in ['unbound_server', 'unbound_control']:
                subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=' + stem, '-keyout', str(folder / (stem + '.key')), '-out', str(folder / (stem + '.pem'))], capture_output=True, check=True)
            for path in folder.iterdir():
                path.chmod(0o600)
            control.check(folder)
            key = folder / 'unbound_control.key'
            original = key.read_bytes()
            key.write_bytes((folder / 'unbound_server.key').read_bytes())
            with self.assertRaises(ValueError):
                control.check(folder)
            key.write_bytes(original)
            key.chmod(0o644)
            with self.assertRaises(ValueError):
                control.check(folder)
            key.chmod(0o600)
            (folder / 'extra').write_text('unexpected')
            with self.assertRaises(ValueError):
                control.check(folder)

    def test_symbolic_control_directory_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'target').mkdir(mode=0o700)
            os.symlink(folder / 'target', folder / 'link')
            with self.assertRaises(ValueError):
                control.check(folder / 'link')


if __name__ == '__main__':
    unittest.main()
