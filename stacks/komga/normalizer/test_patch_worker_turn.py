"""Checked read-only capability installation; altered suppliers stay refused."""
from pathlib import Path
import tempfile
import unittest
import patch_worker_turn as adapter


class CapabilityTests(unittest.TestCase):
    def fixture(self,directory):
        source=Path(__file__).with_name('pack_recovery.py').read_text()
        source=source.replace('    CLEANED_REPORT_ONLY = 1\n','')
        path=Path(directory)/'pack_recovery.py';path.write_text(source)
        return path

    def test_reviewed_supplier_is_idempotent_and_unknown_code_is_not_certified(self):
        with tempfile.TemporaryDirectory() as directory:
            path=self.fixture(directory)
            adapter.cleaned_capability(directory);first=path.read_text()
            self.assertIn('    CLEANED_REPORT_ONLY = 1\n',first)
            adapter.cleaned_capability(directory);self.assertEqual(path.read_text(),first)
            changed=first.replace('    def refresh_cleaned(self, record):\n',
                                  '    def refresh_cleaned(self, record):\n        self.changed = True\n')
            path.write_text(changed)
            with self.assertRaisesRegex(ValueError,'implementation changed'):
                adapter.cleaned_capability(directory)
            self.assertEqual(path.read_text(),changed)

    def test_unknown_capability_is_preserved_without_certification(self):
        with tempfile.TemporaryDirectory() as directory:
            path=self.fixture(directory)
            source=path.read_text().replace('class Packs:\n','class Packs:\n    CLEANED_REPORT_ONLY = True\n')
            path.write_text(source)
            with self.assertRaisesRegex(ValueError,'Unknown cleaned'):
                adapter.cleaned_capability(directory)
            self.assertEqual(path.read_text(),source)


if __name__=='__main__':unittest.main()
