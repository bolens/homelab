import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('token', Path(__file__).with_name('stage-infisical-token.py'))
token = importlib.util.module_from_spec(spec)
spec.loader.exec_module(token)


class TokenConsumerTests(unittest.TestCase):
    def test_consumer_equality_and_change_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            token.write_secret(root / 'cache', 'fixture_$value#literal')
            token.write_secret(root / 'consumer', 'fixture_$value#literal')
            token.check(root / 'cache', root / 'consumer')
            (root / 'consumer').write_text('changed')
            with self.assertRaises(ValueError):
                token.check(root / 'cache', root / 'consumer')
            self.assertEqual((root / 'consumer').read_text(), 'changed')

    def test_public_or_symlinked_credentials_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            token.write_secret(root / 'cache', 'fixture')
            token.write_secret(root / 'consumer', 'fixture')
            (root / 'consumer').chmod(0o644)
            with self.assertRaises(ValueError):
                token.check(root / 'cache', root / 'consumer')
            (root / 'consumer').chmod(0o600)
            (root / 'link').symlink_to(root / 'consumer')
            with self.assertRaises(ValueError):
                token.check(root / 'cache', root / 'link')


if __name__ == '__main__':
    unittest.main()
