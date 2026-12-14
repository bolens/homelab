"""Security behavior for the explicit NetBird configuration staging boundary."""

import argparse
import base64
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).parent
SPEC = importlib.util.spec_from_file_location("netbird_stage", ROOT / "stage-infisical-config.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.directory.chmod(0o700)
        self.args = argparse.Namespace(output=self.directory / "config.yaml",
                                      hostname="vpn.example.com", domain="https://secrets.example.com/api",
                                      project_id="fixture", template=ROOT / "config.yaml.example")
        self.values = [{"key": key, "value": base64.b64encode(bytes([n]) * 32).decode()}
                       for n, key in enumerate(sorted(MODULE.KEYS), 1)]

    def stage(self, values=None):
        result = subprocess.CompletedProcess([], 0, json.dumps(self.values if values is None else values).encode())
        with patch.object(MODULE.subprocess, "run", return_value=result):
            MODULE.stage(self.args)

    def test_private_complete_output_and_refuse_overwrite(self):
        self.stage()
        first = self.args.output.read_bytes()
        self.assertEqual(self.args.output.stat().st_mode & 0o777, 0o600)
        config = yaml.safe_load(first)["server"]
        self.assertEqual(config["auth"]["issuer"], "https://vpn.example.com/oauth2")
        self.assertEqual(config["authSecret"], dict((r["key"], r["value"]) for r in self.values)["NETBIRD_AUTH_SECRET"])
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(self.args.output.read_bytes(), first)

    def test_missing_duplicate_and_malformed_keys_leave_no_file(self):
        for values in [[], self.values + self.values[:1], [{**row, "value": "invalid"} for row in self.values]]:
            with self.assertRaises(ValueError):
                self.stage(values)
            self.assertFalse(self.args.output.exists())

    def test_fetch_failure_preserves_destination(self):
        self.args.output.write_text("existing operator configuration")
        with patch.object(MODULE.subprocess, "run", side_effect=subprocess.CalledProcessError(1, [])):
            with self.assertRaises(subprocess.CalledProcessError):
                MODULE.stage(self.args)
        self.assertEqual(self.args.output.read_text(), "existing operator configuration")

    def test_public_directory_is_rejected_before_fetch(self):
        self.directory.chmod(0o755)
        with patch.object(MODULE.subprocess, "run") as fetch:
            with self.assertRaises(ValueError):
                MODULE.stage(self.args)
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
