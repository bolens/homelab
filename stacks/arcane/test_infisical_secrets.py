"""Exercise role isolation and failure preservation at the secret-delivery boundary."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("arcane_staging", Path(__file__).with_name("stage-infisical-secrets.py"))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.args = argparse.Namespace(output=self.root / "cache.env", domain="https://secrets.example.com", profile=None, project_id="example", role="manager")
        self.values = {"ENCRYPTION_KEY": "a" * 64, "AGENT_ENCRYPTION_KEY": "b" * 64, "AGENT_TOKEN": "arc_pairing-token", "ARCANE_ADMIN_PASSWORD": "private-password"}

    def tearDown(self):
        self.temp.cleanup()

    def result(self):
        return subprocess.CompletedProcess([], 0, json.dumps([{"key": k, "value": v} for k, v in self.values.items()]).encode())

    def test_roles_receive_only_their_runtime_credentials(self):
        for role in STAGING.ROLE_KEYS:
            self.args.role = role
            self.args.output = self.root / (role + ".env")
            with patch.object(STAGING.subprocess, "run", return_value=self.result()):
                STAGING.stage(self.args)
            keys = {line.split("=", 1)[0] for line in self.args.output.read_text().splitlines()}
            self.assertEqual(keys, set(STAGING.ROLE_OUTPUT[role].values()))
            text = self.args.output.read_text()
            for source, target in STAGING.ROLE_OUTPUT[role].items():
                self.assertIn(target + "='" + self.values[source] + "'", text)
            self.assertEqual(self.args.output.stat().st_mode & 0o777, 0o600)

    def test_existing_cache_survives_fetch_failure_and_refused_overwrite(self):
        self.args.output.write_text("accepted-original")
        with patch.object(STAGING.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "infisical")):
            with self.assertRaises(subprocess.CalledProcessError):
                STAGING.stage(self.args)
        with patch.object(STAGING.subprocess, "run", return_value=self.result()):
            with self.assertRaises(FileExistsError):
                STAGING.stage(self.args)
        self.assertEqual(self.args.output.read_text(), "accepted-original")

    def test_invalid_or_missing_keys_create_no_output(self):
        for values in [{"ENCRYPTION_KEY": "short"}, {"AGENT_TOKEN": "other-role"}]:
            self.values = values
            with patch.object(STAGING.subprocess, "run", return_value=self.result()):
                with self.assertRaises(ValueError):
                    STAGING.stage(self.args)
            self.assertFalse(self.args.output.exists())

    def test_shared_directory_is_rejected_before_fetch(self):
        self.root.chmod(0o755)
        with patch.object(STAGING.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                STAGING.stage(self.args)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
