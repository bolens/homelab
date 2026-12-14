import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("broker", Path(__file__).with_name("stage-broker-files.py"))
BROKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BROKER)

VALUES = {
    "GHCR_TOKEN": "fixture-token",
    "GITHUB_APP_PRIVATE_KEY": "-----BEGIN KEY-----\nfixture\n-----END KEY-----\n",
    "WOODPECKER_PUBLIC_KEY": "-----BEGIN PUBLIC KEY-----\nfixture\n-----END PUBLIC KEY-----",
    "GHCR_USERNAME": "fixture-user",
    "GITHUB_APP_ID": "1234567",
}


def run_with(values):
    rows = [{"key": k, "value": v} for k, v in values.items()]
    return patch.object(BROKER.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(rows)))


class BrokerStagingTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.root.chmod(0o700)
        self.args = SimpleNamespace(output=self.root / "broker", profile=None, path="/publisher-broker",
                                    domain="https://secrets.example.com", project_id="fixture")

    def tearDown(self):
        self.directory.cleanup()

    def test_stages_exact_private_files_and_refuses_overwrite(self):
        with run_with(VALUES):
            BROKER.stage(self.args)
            with self.assertRaises(FileExistsError):
                BROKER.stage(self.args)
        self.assertEqual(self.args.output.stat().st_mode & 0o777, 0o700)
        for key, name in BROKER.FILES.items():
            path = self.args.output / name
            self.assertEqual(path.read_bytes(), VALUES[key].encode())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_refuses_placeholders_and_unknown_keys(self):
        for values in ({**VALUES, "GHCR_TOKEN": BROKER.PLACEHOLDER}, {**VALUES, "EXTRA": "x"},
                       {k: v for k, v in VALUES.items() if k != "GHCR_TOKEN"},
                       {**VALUES, "GHCR_TOKEN": "a\nb"}):
            with run_with(values), self.assertRaises(ValueError):
                BROKER.stage(self.args)
            self.assertFalse(self.args.output.exists())

    def test_compare_reports_states_without_values(self):
        live = self.root / "live"
        live.mkdir()
        (live / "ghcr-token").write_text(VALUES["GHCR_TOKEN"])
        (live / "github-app.pem").write_text("old")
        (live / "config.json").write_text(json.dumps({"ghcr_username": "fixture-user", "github_app_id": "7"}))
        with run_with(VALUES):
            values = BROKER.stage(self.args)
        report = BROKER.compare(values, self.args.output, live)
        self.assertEqual(report, {"ghcr-token": "same", "github-app.pem": "differs",
                                  "woodpecker-public.pem": "missing", "ghcr_username": "same",
                                  "github_app_id": "differs"})


if __name__ == "__main__":
    unittest.main()
