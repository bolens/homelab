import base64
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("woodpecker_upgrade", Path(__file__).with_name("woodpecker_upgrade.py"))
WU = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WU)

OVERRIDE = """\
services:
  publisher-broker:
    image: sha256:aaaa
    labels:
      image: not-a-service-image
  server:
    # comment between keys
    image: sha256:bbbb
    environment:
      WOODPECKER_HOST: https://ci.example.com
  agent:
    image: "localhost/woodpecker-agent:old" # pinned
    hostname: runner
  postgres:
    environment:
      POSTGRES_DB: woodpecker
volumes:
  data:
    image: ignored-outside-services
"""


class SetImageTest(unittest.TestCase):
    def test_replaces_only_target_service(self):
        text, old = WU.set_service_image(OVERRIDE, "agent", "localhost/woodpecker-agent:new")
        self.assertEqual(old, "localhost/woodpecker-agent:old")
        self.assertIn('    image: "localhost/woodpecker-agent:new"\n    hostname: runner', text)
        changed = [line for line in text.splitlines() if line not in OVERRIDE.splitlines()]
        self.assertEqual(changed, ['    image: "localhost/woodpecker-agent:new"'])

    def test_skips_comments_and_nested_image_keys(self):
        text, old = WU.set_service_image(OVERRIDE, "server", "localhost/woodpecker-server:new")
        self.assertEqual(old, "sha256:bbbb")
        text, old = WU.set_service_image(text, "publisher-broker", "x")
        self.assertEqual(old, "sha256:aaaa")
        self.assertIn("      image: not-a-service-image", text)
        self.assertIn("    image: ignored-outside-services", text)

    def test_missing_service_or_image_fails(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            WU.set_service_image(OVERRIDE, "missing", "x")
        with self.assertRaisesRegex(ValueError, "0 image keys"):
            WU.set_service_image(OVERRIDE, "postgres", "x")

    def test_cli_preserves_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "docker-compose.override.yml"
            path.write_text(OVERRIDE)
            path.chmod(0o600)
            WU.main(["set-image", str(path), "server", "img:new"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertIn('image: "img:new"', path.read_text())
            self.assertEqual(sorted(os.listdir(directory)), ["docker-compose.override.yml"])


UNIT = """\
[Service]
ExecStartPre=-/usr/bin/docker rm -f woodpecker-agent
ExecStart=/usr/bin/docker run --rm --name woodpecker-agent --env-file /etc/woodpecker-agent/agent.env sha256:1111
ExecStop=/usr/bin/docker stop woodpecker-agent
"""


class UnitTest(unittest.TestCase):
    def test_pin_and_repin(self):
        self.assertEqual(WU.unit_image_pin(UNIT), "sha256:1111")
        repinned = WU.repin_unit(UNIT, "sha256:2222")
        self.assertEqual(WU.unit_image_pin(repinned), "sha256:2222")
        self.assertEqual(repinned.replace("sha256:2222", "sha256:1111"), UNIT)

    def test_requires_single_execstart(self):
        with self.assertRaises(ValueError):
            WU.unit_image_pin(UNIT + "ExecStart=/bin/true other\n")


class HelperTest(unittest.TestCase):
    def test_touched_packages(self):
        patch_text = "+++ b/pipeline/backend/docker/docker.go\n+++ b/pipeline/backend/docker/flags.go\n" \
                     "+++ b/pipeline/frontend/yaml/linter/schema/schema.json\n+++ b/pipeline/frontend/yaml/linter/linter_test.go\n"
        self.assertEqual(WU.touched_go_packages([patch_text]),
                         ["./pipeline/backend/docker/...", "./pipeline/frontend/yaml/linter/..."])

    def test_release_digest(self):
        release = {"assets": [{"name": "woodpecker-src.tar.gz", "size": 3, "digest": "sha256:abc"}]}
        self.assertEqual(WU.release_asset_digest(release, "woodpecker-src.tar.gz"), ("abc", 3))
        with self.assertRaises(ValueError):
            WU.release_asset_digest({"assets": [{"name": "woodpecker-src.tar.gz", "size": 3}]}, "woodpecker-src.tar.gz")

    def test_guest_put_chunks_and_closes(self):
        calls = []

        def fake(self, payload, timeout=60):
            calls.append(payload)
            return 7 if payload["execute"] == "guest-file-open" else {}

        with patch.object(WU.Guest, "agent", fake):
            WU.Guest("qemu:///system", "vm").put("/tmp/x", b"abcdefgh", size=3)
        writes = [base64.b64decode(c["arguments"]["buf-b64"]) for c in calls if c["execute"] == "guest-file-write"]
        self.assertEqual(writes, [b"abc", b"def", b"gh"])
        self.assertEqual(calls[-1], {"execute": "guest-file-close", "arguments": {"handle": 7}})

    def test_remote_uri_uses_multiplexed_ssh(self):
        guest = WU.Guest("qemu+ssh://runner-host/system", "vm")
        try:
            wrapper = Path(guest.env["PATH"].split(os.pathsep)[0]) / "ssh"
            self.assertIn("ControlMaster=auto", wrapper.read_text())
        finally:
            with patch.object(WU.subprocess, "run"):
                guest.close()
        self.assertFalse(wrapper.exists())

    def test_patches_directory_is_a_series(self):
        patches = sorted(WU.PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for p in patches:
            head = p.read_text().splitlines()[:4]
            self.assertTrue(any(line.startswith("Subject: [PATCH") for line in head), p.name)
            self.assertNotRegex(p.read_text(), r"From: .*@(?!users\.noreply\.github\.com)", p.name)


if __name__ == "__main__":
    unittest.main()
