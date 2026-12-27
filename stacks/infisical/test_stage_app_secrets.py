"""Secret delivery boundaries, without network access or private inputs."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("stage_apps", Path(__file__).with_name("stage-app-secrets.py"))
stage_apps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage_apps)


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.values = {"MEALIE_SECRET": "a" * 64, "MEALIE_SESSION_SECRET": "b" * 64,
                       "OIDC_CLIENT_SECRET": "literal$#'value", "LD_SUPERUSER_PASSWORD": "original$#'password",
                       "OIDC_RP_CLIENT_SECRET": "literal$#'value"}
        self.config = {"url": "https://secrets.example.com", "project_id": "own-project",
                       "environment": "prod", "secret_path": "/", "client_id": "reader", "client_secret": "fixture"}
        self.original = stage_apps.support.copy()
        stage_apps.support["load_config"] = lambda path: self.config
        stage_apps.support["request_json"] = self.request
        self.opener = patch.object(stage_apps.urllib.request, "build_opener", return_value=None)
        self.opener.start()

    def tearDown(self):
        self.opener.stop()
        stage_apps.support.clear()
        stage_apps.support.update(self.original)
        self.temp.cleanup()

    def request(self, opener, url, **kwargs):
        if url.endswith("/login"):
            return {"accessToken": "fixture-token"}
        key = url.split("/raw/")[1].split("?")[0]
        self.assertIn("workspaceId=own-project", url)
        return {"secret": {"secretKey": key, "secretValue": self.values[key]}}

    def test_mealie_preserves_file_bytes_and_raw_env(self):
        out = self.root / "candidate"
        stage_apps.stage("mealie", self.root / "reader.json", out)
        self.assertEqual((out / ".secret").read_bytes(), b"a" * 64)
        self.assertEqual((out / ".session_secret").read_bytes(), b"b" * 64)
        self.assertEqual((out / "oauth.env").read_text(), "OIDC_CLIENT_SECRET=literal$#'value\n")
        self.assertEqual((out / ".secret").stat().st_mode & 0o777, 0o600)

    def test_existing_cache_is_never_replaced(self):
        out = self.root / "candidate"
        out.mkdir()
        (out / "oauth.env").write_text("existing")
        with self.assertRaises(FileExistsError):
            stage_apps.stage("linkding", self.root / "reader.json", out)
        self.assertEqual((out / "oauth.env").read_text(), "existing")

    def test_newlines_and_changed_signing_formats_refused(self):
        for key, value in [("OIDC_CLIENT_SECRET", "two\nlines"), ("MEALIE_SECRET", "encoded-or-rotated")]:
            with self.subTest(key=key):
                before = self.values[key]
                self.values[key] = value
                out = self.root / "candidate"
                with self.assertRaises(ValueError):
                    stage_apps.stage("mealie", self.root / "reader.json", out)
                self.assertFalse(out.exists())
                self.values[key] = before

    def test_world_readable_parent_refused(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            stage_apps.stage("linkding", self.root / "reader.json", self.root / "candidate")


if __name__ == "__main__":
    unittest.main()
