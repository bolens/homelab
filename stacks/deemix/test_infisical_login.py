"""Secret staging must preserve accepted files and never expose values."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("deemix_login", Path(__file__).with_name("stage-infisical-login.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.args = SimpleNamespace(output=self.root / "login.json", domain="https://secrets.example.com", profile=None, project_id="fixture")

    def stage(self, rows):
        with patch.object(MODULE.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows).encode())):
            MODULE.stage(self.args)

    def test_native_format_permissions_and_no_overwrite(self):
        self.stage([{"key": "DEEMIX_ARL", "value": "fixture-only-session"}])
        self.assertEqual(json.loads(self.args.output.read_text()), {"arl": "fixture-only-session"})
        self.assertEqual(self.args.output.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            self.stage([{"key": "DEEMIX_ARL", "value": "replacement"}])
        self.assertEqual(json.loads(self.args.output.read_text())["arl"], "fixture-only-session")

    def test_rejects_malformed_exports_without_creating_output(self):
        for rows in [[], [{"key": "OTHER", "value": "x"}], [{"key": "DEEMIX_ARL", "value": ""}], [{"key": "DEEMIX_ARL", "value": "one\ntwo"}], [{"key": "DEEMIX_ARL", "value": None}], [{"key": "DEEMIX_ARL", "value": "a"}] * 2]:
            with self.subTest(rows=rows), self.assertRaises((ValueError, TypeError)):
                self.stage(rows)
            self.assertFalse(self.args.output.exists())

    def test_rejects_shared_directory_and_symlink(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            self.stage([{"key": "DEEMIX_ARL", "value": "fixture"}])
        self.root.chmod(0o700)
        target = self.root / "accepted"
        target.write_text("accepted")
        self.args.output.symlink_to(target)
        with self.assertRaises(FileExistsError):
            self.stage([{"key": "DEEMIX_ARL", "value": "fixture"}])
        self.assertEqual(target.read_text(), "accepted")

    def test_failed_fetch_does_not_create_output(self):
        with patch.object(MODULE.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "infisical")), self.assertRaises(subprocess.SubprocessError):
            MODULE.stage(self.args)
        self.assertFalse(self.args.output.exists())


if __name__ == "__main__":
    unittest.main()
