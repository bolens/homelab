"""Exercise the image refresh against public templates and fake registry data."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import update_images as updater

DIGEST = "sha256:" + "a" * 64
PINS = (("1.2.3", DIGEST), ("v4.5.6", DIGEST))


class ImageTests(unittest.TestCase):
    def test_latest_requires_unique_matching_stable_release(self):
        latest = {"name": "latest", "digest": DIGEST}
        stable = {"name": "v4.5.6", "digest": DIGEST}
        other = [{"name": "v4.5.6-ubi", "digest": DIGEST},
                 {"name": "v4.5.7", "digest": "sha256:" + "b" * 64}]
        with patch.object(updater, "fetch", side_effect=[latest, {"results": other + [stable]}]):
            self.assertEqual(updater.resolve("dashboard"), PINS[1])
        for extra in ([], [stable, dict(stable, name="v4.5.5")]):
            with patch.object(updater, "fetch", side_effect=[latest, {"results": other + extra}]):
                with self.assertRaises(ValueError):
                    updater.resolve("dashboard")

    def test_explicit_tag_and_bad_registry_data(self):
        with patch.object(updater, "fetch", return_value={"name": "1.2.3", "digest": DIGEST}) as fetch:
            self.assertEqual(updater.resolve("netbird-server", "1.2.3"), PINS[0])
            fetch.assert_called_once()
            fetch.return_value["digest"] = "sha256:short"
            with self.assertRaises(ValueError):
                updater.resolve("netbird-server", "1.2.3")
            with self.assertRaises(ValueError):
                updater.resolve("netbird-server", "1.2.3-rc")

    def test_preview_apply_and_repeat_preserve_customizations(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            compose = root / "docker-compose.yml"
            docs = root / "README.md"
            original = (updater.ROOT / compose.name).read_text().replace("mem_limit: 2g", "mem_limit: 3g")
            compose.write_text(original)
            docs.write_text((updater.ROOT / docs.name).read_text())
            before = docs.read_text()
            updater.update(root, *PINS)
            self.assertEqual((compose.read_text(), docs.read_text()), (original, before))
            updater.update(root, *PINS, write=True)
            after = compose.read_text()
            self.assertIn("mem_limit: 3g", after)
            for tag, digest in PINS:
                self.assertIn(f":{tag}@{digest}", after)
                self.assertIn(f"**{tag}**", docs.read_text())
            with patch.object(Path, "write_text", side_effect=AssertionError("unexpected rewrite")):
                updater.update(root, *PINS, write=True)
            compose.write_text(original + original)
            with self.assertRaises(ValueError):
                updater.update(root, *PINS, write=True)
            self.assertEqual(compose.read_text(), original + original)
