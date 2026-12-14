"""Ensure DNS maintenance cannot change an unexpected record or proxy policy."""

import argparse
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("netbird_dns", Path(__file__).with_name("update-cloudflare-dns.py"))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class DNSUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        token = Path(self.temp.name) / "cache.env"
        token.write_text("CLOUDFLARE_API_TOKEN='fixture-token'\n")
        token.chmod(0o600)
        self.args = argparse.Namespace(token_env_file=token, zone_id="fixture-zone",
                                      record_id="fixture-record", hostname="vpn.example.com")
        self.current = {"name": "vpn.example.com", "type": "A", "proxied": False,
                        "content": "8.8.4.4"}

    def exercise(self, record, changed=True):
        calls = []

        class Opener:
            def open(self, request, timeout):
                if isinstance(request, str):
                    return io.BytesIO(b"8.8.8.8")
                calls.append(request)
                response = record if request.method == "GET" else {**record, "content": "8.8.8.8"}
                return io.BytesIO(json.dumps({"success": True, "result": response}).encode())

        with patch.object(MODULE.urllib.request, "build_opener", return_value=Opener()):
            MODULE.update(self.args)
        return calls

    def test_change_only_existing_address(self):
        calls = self.exercise(self.current)
        self.assertEqual([r.method for r in calls], ["GET", "PATCH"])
        self.assertEqual(json.loads(calls[-1].data), {"content": "8.8.8.8"})

    def test_current_address_needs_no_mutation(self):
        calls = self.exercise({**self.current, "content": "8.8.8.8"})
        self.assertEqual([r.method for r in calls], ["GET"])

    def test_wrong_identity_or_proxy_policy_refuses_update(self):
        for diff in [{"name": "other.example.com"}, {"type": "CNAME"}, {"proxied": True}]:
            with self.assertRaises(ValueError):
                self.exercise({**self.current, **diff})

    def test_redirects_refused(self):
        with self.assertRaises(ValueError):
            MODULE.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.example.com")


if __name__ == "__main__":
    unittest.main()
