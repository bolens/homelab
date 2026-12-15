"""Selected events and retry semantics for the optional adapter."""

import tempfile
import unittest
from pathlib import Path

from komodo_bridge import Delivery, convert


def alert(kind="RepoBuildFailed"):
    return {
        "ts": 123,
        "data": {"type": kind, "data": {"name": "example", "log": "private"}},
    }


class DeliveryTests(unittest.TestCase):
    def test_selected_operations_only_and_no_logs(self):
        self.assertIsNone(convert(alert("ServerUnreachable")))
        self.assertNotIn("private", str(convert(alert())))
        self.assertEqual(convert(alert())["priority"], 7)
        self.assertIn("No operation", convert(alert("Test"))["message"])

    def test_deduplication_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "state.db")
            sent = []
            delivery = Delivery(path, sent.append)
            delivery.deliver(alert())
            delivery.deliver(alert())
            delivery.db.close()
            reopened = Delivery(path, sent.append)
            reopened.deliver(alert())
            reopened.deliver({**alert(), "ts": 124})
            self.assertEqual(len(sent), 2)
            reopened.db.close()

    def test_failed_delivery_remains_retryable(self):
        with tempfile.TemporaryDirectory() as directory:

            def fail(_message):
                raise TimeoutError()

            delivery = Delivery(str(Path(directory) / "state.db"), fail)
            with self.assertRaises(TimeoutError):
                delivery.deliver(alert())
            sent = []
            delivery.send = sent.append
            delivery.deliver(alert())
            self.assertEqual(len(sent), 1)
            delivery.db.close()


if __name__ == "__main__":
    unittest.main()
