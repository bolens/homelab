import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from broker import Broker, MARKER, origin, resolve
from definitions import definitions


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = {"id": "7", "target_gate": True, "goal": "Inspect selected assets.\n" + MARKER + "https://app.example.com",
                       "llm_profile_id": "1"}
        self.calls = []
        self.rules = [{"enabled": True, "action": "block", "kind": "exact_domain", "pattern": "blocked.example.com", "note": "Preserve"}]
        self.config = {"allowed_origins": ["https://app.example.com", "https://other.example.com"],
                       "inventory": [{"origin": "https://app.example.com", "services": [{"image": "example/service@sha256:fixture"}]}]}
        self.broker = Broker(self.config, self.tmp.name, api=self.api)
        self.payload = {"parent_task_id": "7", "origin": "https://app.example.com"}

    def api(self, method, path, body=None):
        self.calls.append((method, path, copy.deepcopy(body)))
        if method == "POST":
            return {"id": "8"}
        return {"rules": self.rules} if path.endswith("intercept-rules") else self.parent

    def test_scope_refuses_missing_gate_wrong_origin_and_missing_selection(self):
        for parent in [{**self.parent, "target_gate": False}, {**self.parent, "goal": "No explicit origins"}]:
            self.parent = parent
            with self.assertRaises(ValueError):
                self.broker.invoke("homelab_service_inventory", self.payload)
        self.parent = {"id": "7", "target_gate": True, "goal": MARKER + "https://app.example.com"}
        with self.assertRaises(ValueError):
            self.broker.invoke("homelab_service_inventory", {**self.payload, "origin": "https://other.example.com"})

    def test_origin_validation_and_resolved_metadata_rejection(self):
        for value in ["https://*.example.com", "https://a.example.com:0", "http://a.example.com", "https://a.example.com/x",
                      "https://user:pw@a.example.com", "https://169.254.169.254", "https://127.0.0.1"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                origin(value)
        with patch("broker.socket.getaddrinfo", return_value=[(None, None, None, None, ("169.254.169.254", 443))]):
            with self.assertRaises(ValueError):
                resolve("app.example.com", 443)

    def test_child_preview_inherits_blocks_gate_profile_budget_and_source(self):
        result = self.broker.invoke("homelab_spawn_scoped_task", {**self.payload, "goal": "Retest login"})
        body = result["request"]
        self.assertTrue(body["target_gate"])
        self.assertFalse(body["seed_first_intent"])
        self.assertEqual(body["timeout_seconds"], 900)
        self.assertEqual(body["source_task_ids"], ["7"])
        self.assertEqual(body["llm_profile_id"], 1)
        self.assertIn(self.rules[0], body["intercept_rules"])
        self.assertIn("other.example.com", [r["pattern"] for r in body["intercept_rules"]])
        self.assertFalse(any(call[0] == "POST" for call in self.calls))

    def test_child_duplicate_and_uncertain_outcome_persist_across_broker_restart(self):
        payload = {**self.payload, "goal": "Retest login", "execute": True, "request_id": "fixture-1234"}
        result = self.broker.invoke("homelab_spawn_scoped_task", payload)
        other = Broker(self.config, self.tmp.name, api=self.api)
        self.assertEqual(other.invoke("homelab_spawn_scoped_task", payload), result)
        self.assertEqual(sum(c[0] == "POST" for c in self.calls), 1)
        with self.assertRaises(ValueError):
            other.invoke("homelab_spawn_scoped_task", {**payload, "goal": "Different work"})
        def uncertain(method, path, body=None):
            if method == "POST":
                raise TimeoutError("Ambiguous response")
            return self.api(method, path, body)
        other.api = uncertain
        with self.assertRaises(TimeoutError):
            other.invoke("homelab_spawn_scoped_task", {**payload, "request_id": "uncertain-123"})
        other.api = self.api
        with self.assertRaises(ValueError):
            other.invoke("homelab_spawn_scoped_task", {**payload, "request_id": "uncertain-123"})

    def test_arbitrary_flags_templates_and_nonboolean_execute_rejected(self):
        for extra in [{"args": "--script exploit"}, {"templates": "https://other.example.com"}, {"execute": "true"}]:
            with self.assertRaises(ValueError):
                self.broker.invoke("homelab_bounded_scan", {**self.payload, "engine": "nmap", **extra})
        with self.assertRaises(ValueError):
            self.broker.invoke("homelab_bounded_scan", {**self.payload, "engine": "shell"})
        with self.assertRaises(ValueError):
            self.broker.invoke("homelab_spawn_scoped_task", {**self.payload, "goal": "Retest", "timeout_seconds": 0})

    def test_inventory_is_curated_and_only_returns_selected_origin(self):
        result = self.broker.invoke("homelab_service_inventory", self.payload)
        self.assertEqual(len(result["inventory"]), 1)
        self.assertIn("Curated", result["provenance"])
        self.assertFalse(any(c[0] == "POST" for c in self.calls))

    def test_native_definitions_cover_all_four_and_keep_credentials_out_of_source(self):
        specs = definitions("fixture-only")
        self.assertEqual(len(specs), 4)
        self.assertTrue(all(t["enabled"] and t["deferred"] and t["kind"] == "http" for t in specs))
        self.assertTrue(all(t["exec"]["body"] == "{payload}" and not t["exec"]["use_recording_proxy"] for t in specs))


class LocalNetworkFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.requests = []
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(cls.root/"key.pem"),
                        "-out", str(cls.root/"cert.pem"), "-days", "1", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"],
                       capture_output=True, check=True)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_HEAD(self):
                cls.requests.append((self.command, self.path))
                self.send_response(302)
                self.send_header("Location", "https://outside.example.com/never-follow")
                self.send_header("Content-Length", "0")
                self.end_headers()
            def do_GET(self):
                cls.requests.append((self.command, self.path))
                self.send_response(200)
                body = b"<html><title>ARTEX isolated fixture</title></html>"
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cls.root/"cert.pem", cls.root/"key.pem")
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.target = f"https://localhost:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def test_tls_hostname_verification_and_redirect_not_followed(self):
        trust = ssl.create_default_context(cafile=str(self.root/"cert.pem"))
        with patch("broker.ssl.create_default_context", return_value=trust):
            result = Broker.inspect(self.target, "127.0.0.1")
        self.assertTrue(result["tls"]["certificate_verified"])
        self.assertEqual(result["status"], 302)
        self.assertFalse(result["redirect_followed"])
        self.assertEqual(result["method"], "HEAD")

    def test_installed_scanners_execute_only_against_isolated_fixture(self):
        if os.environ.get("ARTEX_SCANNER_FIXTURES") != "1" or not all(shutil.which(x) for x in ["nmap", "httpx", "nuclei"]):
            self.skipTest("Image-only scanner fixture requires the ARTEX binaries")
        Path("/tmp/tool-home").mkdir(exist_ok=True)
        broker = Broker({"allowed_origins": [self.target]}, self.tmp.name, api=lambda *args: {})
        for engine in ["nmap", "httpx", "nuclei"]:
            with self.subTest(engine=engine):
                result = broker.run_scan({"engine": engine}, self.target, ["127.0.0.1"])
                self.assertEqual(result["exit_code"], 0, result["output"])
                self.assertIn("localhost" if engine != "nmap" else "open", result["output"])
                self.assertLess(result["elapsed_seconds"], 75)


if __name__ == "__main__":
    unittest.main()
