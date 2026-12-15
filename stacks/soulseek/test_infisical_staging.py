import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "soulseek_staging", Path(__file__).with_name("stage-infisical-secrets.py"))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class StagingTest(unittest.TestCase):
    def test_literal_values_private_file_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidate"
            args = SimpleNamespace(output=output, profile=None, domain="https://secrets.example.com",
                                   project_id="fixture")
            rows = [{"key": k, "value": "literal$#'\\value"} for k in STAGING.KEYS]
            with patch.object(STAGING.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                self.assertIn("=literal$#'\\value\n", output.read_text())
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)

    def test_bad_exports_and_failed_fetch_leave_no_file(self):
        valid = [{"key": k, "value": "fixture"} for k in STAGING.KEYS]
        cases = [valid[:-1], valid + [valid[0]],
                 valid + [{"key": "UNRELATED", "value": "fixture"}],
                 [dict(row, value="line\nbreak") for row in valid]]
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(output=Path(directory) / "candidate", profile=None,
                                   domain="https://secrets.example.com", project_id="fixture")
            for rows in cases:
                with patch.object(STAGING.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows))):
                    with self.assertRaises(ValueError):
                        STAGING.stage(args)
                self.assertFalse(args.output.exists())
            with patch.object(STAGING.subprocess, "run", side_effect=subprocess.TimeoutExpired("fixture", 1)):
                with self.assertRaises(subprocess.TimeoutExpired):
                    STAGING.stage(args)
            self.assertFalse(args.output.exists())


if __name__ == "__main__":
    unittest.main()
