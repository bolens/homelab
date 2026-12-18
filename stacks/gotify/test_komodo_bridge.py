"""Deduplication, retry and routing semantics of the shared event adapter."""

import tempfile
import unittest
from pathlib import Path

from komodo_bridge import Delivery, Handler


def message(_payload):
    return {"title": "test", "_channel": "gitea"}


def event(ts=123):
    return {"ts": ts, "id": "example"}


class DeliveryTests(unittest.TestCase):
    def test_deduplication_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "state.db")
            sent = []
            delivery = Delivery(path, sent.append)
            delivery.deliver(event(), message)
            delivery.deliver(event(), message)
            delivery.db.close()
            reopened = Delivery(path, sent.append)
            reopened.deliver(event(), message)
            reopened.deliver(event(124), message)
            self.assertEqual(len(sent), 2)
            reopened.db.close()

    def test_failed_delivery_remains_retryable(self):
        with tempfile.TemporaryDirectory() as directory:

            def fail(_message):
                raise TimeoutError()

            delivery = Delivery(str(Path(directory) / "state.db"), fail)
            with self.assertRaises(TimeoutError):
                delivery.deliver(event(), message)
            sent = []
            delivery.send = sent.append
            delivery.deliver(event(), message)
            self.assertEqual(len(sent), 1)
            delivery.db.close()

    def test_retired_komodo_route_is_not_served(self):
        replies = []

        class Probe(Handler):
            def __init__(self):
                self.path = "/komodo/" + "x" * 40

            def reply(self, status):
                replies.append(status)

        Probe().do_POST()
        self.assertEqual(replies, [404])


if __name__ == "__main__":
    unittest.main()
