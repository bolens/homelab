import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ENV = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
SCRIPT = Path(__file__).resolve().parents[1] / 'refresh-mylar-pins.py'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class RefreshMylarPinsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        config = self.root / 'stacks/mylar3/config'
        (config / 'fixtures').mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True, env=ENV)
        self.leaf = config / 'leaf.py'
        self.leaf.write_text('VALUE = 1\n')
        self.copy = config / 'fixtures/leaf.py'
        self.copy.write_text('VALUE = 1\n')
        self.middle = config / 'middle.py'
        self.middle.write_text(f"PINS = {{'leaf.py': '{sha(self.leaf.read_bytes())}'}}\n")
        self.manifest = config / 'sources.json'
        self.manifest.write_text(json.dumps([{'path': 'middle.py', 'sha256': sha(self.middle.read_bytes())}]))
        self.history = config / 'historical_sources.json'
        self.history.write_text(json.dumps({'middle.py': sha(self.middle.read_bytes())}))
        subprocess.run(['git', '-C', str(self.root), 'add', '-A'], check=True, env=ENV)
        spec = importlib.util.spec_from_file_location('refresh_pins', SCRIPT)
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)
        self.tool.ROOT = self.root
        self.tool.MAP = config / 'PIN-MAP.json'
        self.tool.SOURCES = config / 'SOURCES.json'
        files = self.tool.tracked()
        self.tool.SOURCES.write_bytes(self.tool.sources_document(files))
        self.tool.save_map(self.tool.scan(files))

    def tearDown(self):
        self.tmp.cleanup()

    def test_consistent_tree_checks_clean(self):
        self.assertEqual(self.tool.check(), 0)

    def test_edit_cascades_to_a_fixed_point(self):
        frozen = self.history.read_text()
        self.leaf.write_text('VALUE = 2\n')
        self.assertEqual(self.tool.check(), 1)
        self.tool.write()
        self.assertIn(sha(self.leaf.read_bytes()), self.middle.read_text())
        self.assertEqual(json.loads(self.manifest.read_text())[0]['sha256'], sha(self.middle.read_bytes()))
        self.assertEqual(self.history.read_text(), frozen, 'historical records keep old hashes')
        self.assertEqual(self.tool.check(), 0)

    def test_removed_target_is_reported(self):
        self.leaf.unlink()
        self.copy.unlink()
        with self.assertRaises(self.tool.PinError):
            self.tool.write()

    def test_removed_target_and_its_pin_drop_out(self):
        self.leaf.unlink()
        self.copy.unlink()
        self.middle.write_text('PINS = {}\n')
        self.tool.write()
        self.assertEqual(self.tool.check(), 0)
        self.assertNotIn('leaf.py', self.tool.MAP.read_text())


    def test_check_refuses_a_map_that_still_lists_deleted_targets(self):
        self.tool.write()
        self.leaf.unlink()
        self.copy.unlink()
        self.middle.write_text('PINS = {}\n')
        self.assertEqual(self.tool.check(), 1)
        self.tool.write()
        self.assertEqual(self.tool.check(), 0)

    def test_new_sources_count_before_staging_but_scratch_does_not(self):
        config = self.root / 'stacks/mylar3/config'
        (config / 'new_helper.py').write_text('NEW = 1\n')
        (config / 'new_ui.js').write_text('export const x = 1;\n')
        scratch = ('middle.py.orig', 'middle.py.rej', 'notes.bak', '.middle.py.swp', 'middle.py~')
        for name in scratch:
            (config / name).write_text('leftover\n')
        listed = self.tool.tracked()
        self.assertIn('stacks/mylar3/config/new_helper.py', listed)
        self.assertIn('stacks/mylar3/config/new_ui.js', listed)
        for name in scratch:
            self.assertNotIn('stacks/mylar3/config/' + name, listed)

if __name__ == '__main__':
    unittest.main()
