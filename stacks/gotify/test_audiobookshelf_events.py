"""Producer filtering, fixed destination and retry semantics."""

import tempfile
import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from audiobookshelf_events import EVENTS, WindowDelivery, convert
from komodo_bridge import Handler


def payload(url="abs://backup-failed"):
    return {"urls": [url], "title": EVENTS[url], "body": "Check Audiobookshelf logs."}


class AudiobookshelfTests(unittest.TestCase):
    def test_only_selected_events_and_fixed_destination(self):
        self.assertEqual(convert(payload())["_channel"], "audiobookshelf")
        for bad in [None, {}, {**payload(), "urls": ["http://example.com"]},
                    {**payload(), "urls": list(EVENTS)}, {**payload(), "title": "Backup Completed"}]:
            with self.assertRaises(ValueError):
                convert(bad)

    def test_persistent_retry_window_and_later_recurrence(self):
        with tempfile.TemporaryDirectory() as directory:
            now = [1000]
            sent = []
            path = str(Path(directory) / "abs.db")
            delivery = WindowDelivery(path, sent.append, lambda: now[0])
            delivery.deliver(payload())
            delivery.db.close()
            delivery = WindowDelivery(path, sent.append, lambda: now[0])
            delivery.deliver(payload())
            delivery.deliver(payload("abs://rss-disabled"))
            self.assertEqual(len(sent), 2)
            now[0] += 301
            delivery.deliver(payload())
            self.assertEqual(len(sent), 3)
            delivery.db.close()

    def test_failed_delivery_remains_retryable(self):
        with tempfile.TemporaryDirectory() as directory:
            def fail(_message):
                raise TimeoutError()
            delivery = WindowDelivery(str(Path(directory) / "abs.db"), fail)
            with self.assertRaises(TimeoutError):
                delivery.deliver(payload())
            sent = []
            delivery.send = sent.append
            delivery.deliver(payload())
            self.assertEqual(len(sent), 1)
            delivery.db.close()

    def test_http_authentication_validation_and_duplicate_acknowledgement(self):
        with tempfile.TemporaryDirectory() as directory:
            sent = []
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            server.audiobookshelf_delivery = WindowDelivery(str(Path(directory) / "abs.db"), sent.append)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch.dict(os.environ, {"GOTIFY_AUDIOBOOKSHELF_SECRET": "x" * 40}):
                    def post(value, token="x" * 40):
                        request = Request(
                            f"http://127.0.0.1:{server.server_port}/audiobookshelf/{token}",
                            data=json.dumps(value).encode(), headers={"Content-Type": "application/json"},
                        )
                        try:
                            with urlopen(request, timeout=2) as response:
                                return response.status
                        except HTTPError as error:
                            error.close()
                            return error.code
                    self.assertEqual(post(payload(), "incorrect"), 401)
                    self.assertEqual(post({**payload(), "urls": ["http://example.com"]}), 400)
                    self.assertEqual(sent, [])
                    self.assertEqual(post(payload()), 204)
                    self.assertEqual(post(payload()), 204)
                    self.assertEqual(len(sent), 1)
            finally:
                server.shutdown()
                server.server_close()
                server.audiobookshelf_delivery.db.close()
