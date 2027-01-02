import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_trust  # noqa: E402


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class SourceTrustTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'pkg').mkdir()
        self.files = {'pkg/helper.py': b'VALUE = 41\n', 'top.py': b'from_trust = True\n'}
        for name, raw in self.files.items():
            (self.root / name).write_bytes(raw)
        self.write_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def write_manifest(self, hashes=None):
        hashes = hashes or {name: sha(raw) for name, raw in self.files.items()}
        raw = source_trust.manifest_document(hashes)
        (self.root / 'SOURCES.json').write_bytes(raw)
        self.trust_root = sha(raw)

    def open(self):
        return source_trust.Sources(self.root, self.trust_root)

    def test_reads_loads_and_reports_reviewed_hashes(self):
        with self.open() as sources:
            self.assertEqual(sources.read('pkg/helper.py'), b'VALUE = 41\n')
            module = sources.load('pkg/helper.py', register=False)
            self.assertEqual(module.VALUE, 41)
            self.assertIs(module.__source_trust__, sources)
            self.assertEqual(sources.sha256('top.py'), sha(self.files['top.py']))
            sources.verify_unchanged()

    def test_wrong_trust_root_refuses(self):
        with self.assertRaisesRegex(source_trust.Held, 'trust-root'):
            source_trust.Sources(self.root, '0' * 64)

    def test_changed_file_refuses(self):
        (self.root / 'top.py').write_bytes(b'from_trust = False\n')
        with self.open() as sources, self.assertRaisesRegex(source_trust.Held, 'source-hash'):
            sources.read('top.py')

    def test_unlisted_file_refuses(self):
        (self.root / 'extra.py').write_bytes(b'X = 1\n')
        with self.open() as sources, self.assertRaisesRegex(source_trust.Held, 'not-reviewed'):
            sources.read('extra.py')

    def test_symlinked_source_refuses(self):
        (self.root / 'top.py').unlink()
        os.symlink(self.root / 'pkg/helper.py', self.root / 'top.py')
        with self.open() as sources, self.assertRaises((source_trust.Held, OSError)):
            sources.read('top.py')

    def test_escaping_names_refuse(self):
        with self.open() as sources:
            for name in ('../top.py', '/etc/passwd', 'pkg//helper.py', 'pkg/./helper.py', ''):
                with self.assertRaises(source_trust.Held):
                    sources.read(name)

    def test_replacement_after_read_is_detected(self):
        with self.open() as sources:
            sources.read('top.py')
            path = self.root / 'top.py'
            # An open handle keeps the old inode in use. Without it, ext4 can reuse the
            # number within one clock tick and leave the replacement indistinguishable.
            with path.open('rb'):
                path.unlink()
                path.write_bytes(self.files['top.py'])
            with self.assertRaisesRegex(source_trust.Held, 'file-final'):
                sources.verify_unchanged()

    def test_duplicate_manifest_keys_refuse(self):
        row = b'{"path": "top.py", "sha256": "%s"}' % sha(self.files['top.py']).encode()
        raw = b'{"version": 2, "files": [%s, %s]}' % (row, row)
        (self.root / 'SOURCES.json').write_bytes(raw)
        with self.assertRaisesRegex(source_trust.Held, 'duplicate'):
            source_trust.Sources(self.root, sha(raw))


if __name__ == '__main__':
    unittest.main()
