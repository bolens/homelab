import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("staging", Path(__file__).with_name("stage-infisical-secrets.py"))
STAGING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STAGING)


class StagingTest(unittest.TestCase):
    def test_literal_cache_and_compose_delivery(self):
        values = {key: " literal$#'\\value " for key in STAGING.KEYS}
        values["WOODPECKER_SECRET_EXTENSION_NETRC"] = "false"
        rows = [{"key": k, "value": v} for k, v in values.items()]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            args = SimpleNamespace(output=root / "infisical.env", profile=None,
                                   domain="https://secrets.example.com", project_id="fixture")
            with patch.object(STAGING.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
                self.assertEqual(args.output.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError):
                    STAGING.stage(args)
            for name in ["docker-compose.yml", "docker-compose.infisical.yml"]:
                shutil.copyfile(Path(__file__).with_name(name), root / name)
            shutil.copyfile(Path(__file__).with_name("stack.env.example"), root / "stack.env")
            # No secret assignment from the example may shadow the cache.
            lines = (root / "stack.env").read_text().splitlines()
            (root / "stack.env").write_text("\n".join(line for line in lines if line.split("=", 1)[0] not in values) + "\n")
            result = subprocess.run(["docker", "compose", "--env-file", str(args.output),
                                     "--env-file", str(root / "stack.env"), "-f", str(root / "docker-compose.yml"),
                                     "-f", str(root / "docker-compose.infisical.yml"), "config", "--format", "json"],
                                    env={"PATH": os.environ["PATH"]}, capture_output=True, check=True)
            services = json.loads(result.stdout)["services"]
            delivered = {k: v for service in services.values() for k, v in service.get("environment", {}).items() if k in values}
            for key, value in values.items():
                self.assertEqual(delivered[key], value.replace("$", "$$"))

    def test_extension_netrc_is_optional(self):
        rows = [{"key": key, "value": "fixture"} for key in STAGING.KEYS if key != "WOODPECKER_SECRET_EXTENSION_NETRC"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            args = SimpleNamespace(output=root / "cache", profile=None,
                                   domain="https://secrets.example.com", project_id="fixture")
            with patch.object(STAGING.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows))):
                STAGING.stage(args)
            self.assertNotIn("WOODPECKER_SECRET_EXTENSION_NETRC", args.output.read_text())

    def test_rejects_invalid_export_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            args = SimpleNamespace(output=root / "cache", profile=None,
                                   domain="https://secrets.example.com", project_id="fixture")
            cases = [[], [{"key": k, "value": "bad\nvalue"} for k in STAGING.KEYS],
                     [{"key": k, "value": "fixture"} for k in STAGING.KEYS] + [{"key": "UNEXPECTED", "value": "fixture"}]]
            for rows in cases:
                with patch.object(STAGING.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows))):
                    with self.assertRaises(ValueError):
                        STAGING.stage(args)
                self.assertFalse(args.output.exists())


if __name__ == "__main__":
    unittest.main()
