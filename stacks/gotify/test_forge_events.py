"""Signed source boundaries, semantic duplicates, and non-overlapping alerts."""

import hashlib
import hmac
import multiprocessing
import tempfile
import time
import unittest
from pathlib import Path

from forge_events import authentic, convert_forge
from komodo_bridge import Delivery
from woodpecker_poll import terminal_event

ORIGIN = "https://ci.example.com"


def status(state="failure", workflow=1):
    return {
        "repository": {"id": 3, "full_name": "example/project"},
        "state": state,
        "context": f"ci/woodpecker/push/workflow-{workflow}",
        "target_url": f"{ORIGIN}/repos/5/pipeline/8/{workflow}",
        "description": "private log text must not be forwarded",
    }


def concurrent_sender(database, counter, barrier):
    def send(_message):
        time.sleep(0.1)
        with open(counter, "ab") as output:
            output.write(b"1")

    delivery = Delivery(database, send)
    barrier.wait(timeout=10)
    delivery.deliver({}, converter=lambda _p: {"title": "test"}, key="same-event")
    delivery.db.close()


class ForgeTests(unittest.TestCase):
    def test_webhook_and_poller_processes_deliver_once(self):
        ctx = multiprocessing.get_context("spawn")
        with tempfile.TemporaryDirectory() as directory:
            db = str(Path(directory) / "state.db")
            counter = str(Path(directory) / "sent")
            barrier = ctx.Barrier(2)
            processes = [
                ctx.Process(target=concurrent_sender, args=(db, counter, barrier))
                for _ in range(2)
            ]
            for process in processes:
                process.start()
            for process in processes:
                process.join(timeout=15)
                self.assertEqual(process.exitcode, 0)
            self.assertEqual(Path(counter).read_bytes(), b"1")

    def test_poller_and_webhook_use_same_pipeline_identity(self):
        repo = {"id": 5, "forge_remote_id": "3", "full_name": "example/project"}
        pipeline = {"number": 8, "status": "error", "finished": 123}
        api = terminal_event(repo, pipeline, 120, ORIGIN)
        webhook = convert_forge(status(), "status", ORIGIN)
        self.assertEqual(api[1], webhook[1])
        self.assertIsNone(terminal_event(repo, pipeline, 124, ORIGIN))

    def test_signature(self):
        secret = "s" * 40
        body = b'{"activity":1}'
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(authentic(body, signature, secret))
        self.assertFalse(authentic(body + b" ", signature, secret))
        self.assertFalse(authentic(body, signature, ""))

    def test_workflow_failures_share_pipeline_identity(self):
        first, key = convert_forge(status(), "status", ORIGIN)
        second, other_key = convert_forge(status(workflow=2), "status", ORIGIN)
        self.assertEqual(key, other_key)
        self.assertEqual(first, second)
        self.assertNotIn("private", str(first))
        with tempfile.TemporaryDirectory() as directory:
            sent = []
            delivery = Delivery(str(Path(directory) / "state.db"), sent.append)
            for message, identity in [(first, key), (second, other_key)]:
                delivery.deliver({}, converter=lambda _p: message, key=identity)
            self.assertEqual(len(sent), 1)
            delivery.db.close()

    def test_status_filter(self):
        for state in ["pending", "running", "success"]:
            self.assertIsNone(convert_forge(status(state), "status", ORIGIN))
        payload = status()
        payload["target_url"] = "https://unrelated.example/repos/5/pipeline/8/1"
        self.assertIsNone(convert_forge(payload, "status", ORIGIN))
        payload = status()
        payload["context"] = "unrelated-ci"
        self.assertIsNone(convert_forge(payload, "status", ORIGIN))
        self.assertIsNone(convert_forge({}, "push", ORIGIN))

    def test_release_and_pr_retries(self):
        release = {
            "repository": {"id": 3, "full_name": "example/project"},
            "action": "published",
            "release": {"id": 7, "tag_name": "v1"},
        }
        first = convert_forge(release, "release", ORIGIN)
        retry = convert_forge({**release, "sender": {"id": 1}}, "release", ORIGIN)
        self.assertEqual(first, retry)
        pr = {**release, "action": "closed", "pull_request": {"id": 9, "merged": False}}
        self.assertIsNone(convert_forge(pr, "pull_request", ORIGIN))
        pr["pull_request"]["merged"] = True
        self.assertIn("merged", convert_forge(pr, "pull_request", ORIGIN)[0]["title"])


if __name__ == "__main__":
    unittest.main()
