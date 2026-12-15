#!/usr/bin/env python3
"""Deliver selected Komodo operation events to Gotify with persistent deduplication."""

import hashlib
import hmac
import json
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from forge_events import authentic, convert_forge

FAILURES = {"BuildFailed", "RepoBuildFailed", "ProcedureFailed", "ActionFailed"}
EVENTS = FAILURES | {"Test", "StackAutoUpdated"}
MAX_BYTES = 65536
LOCK = threading.Lock()


def convert(payload):
    """Keep operation metadata, never forward arbitrary logs or secrets."""
    if not isinstance(payload, dict):
        raise ValueError("invalid alert")
    event = payload.get("data")
    if not isinstance(event, dict) or not isinstance(event.get("data"), dict):
        raise ValueError("invalid event")
    kind = event.get("type")
    if kind not in EVENTS:
        return None
    name = event["data"].get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 256:
        raise ValueError("invalid resource name")
    if not isinstance(payload.get("ts"), int):
        raise ValueError("invalid timestamp")
    return {
        "title": f"Komodo {kind}: {name}",
        "message": (
            "Delivery test from Komodo. No operation was run."
            if kind == "Test"
            else f"{kind}: {name}. Review the operation in Komodo."
        ),
        "priority": 7 if kind in FAILURES else 2,
    }


def event_key(payload):
    # Include resolution state so a producer's state transition is distinct.
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class Delivery:
    def __init__(self, path, send):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS delivered (key TEXT PRIMARY KEY, seq INTEGER)"
        )
        self.send = send

    def deliver(self, payload, converter=convert, key=None):
        message = converter(payload)
        if message is None:
            return
        key = key or event_key(payload)
        with LOCK:
            # The webhook and API poller can race in separate processes.
            self.db.execute("BEGIN IMMEDIATE")
            try:
                if self.db.execute(
                    "SELECT 1 FROM delivered WHERE key=?", (key,)
                ).fetchone():
                    self.db.rollback()
                    return
                self.send(message)
                # Mark only successful delivery. Failed requests remain retryable.
                self.db.execute(
                    "INSERT INTO delivered VALUES (?, COALESCE((SELECT MAX(seq)+1 FROM delivered),1))",
                    (key,),
                )
                self.db.execute(
                    "DELETE FROM delivered WHERE key NOT IN (SELECT key FROM delivered ORDER BY seq DESC LIMIT 10000)"
                )
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise


def send(message):
    message = dict(message)
    channel = message.pop("_channel", "komodo")
    token_key = {
        "komodo": "GOTIFY_TOKEN_KOMODO",
        "gitea": "GOTIFY_TOKEN_GITEA",
        "woodpecker": "GOTIFY_TOKEN_WOODPECKER",
        "audiobookshelf": "GOTIFY_TOKEN_AUDIOBOOKSHELF",
    }[channel]
    req = Request(
        "http://gotify:80/message",
        data=json.dumps(message).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Gotify-Key": os.environ[token_key],
        },
    )
    with urlopen(req, timeout=10) as response:
        json.load(response)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format, *args):
        # Komodo supports capability URLs; never log their paths.
        pass

    def reply(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self.reply(200 if self.path == "/health" else 404)

    def do_POST(self):
        forge = self.path == "/gitea"
        audiobookshelf = self.path.startswith("/audiobookshelf/")
        token = os.environ.get(
            "GOTIFY_AUDIOBOOKSHELF_SECRET" if audiobookshelf else "GOTIFY_EVENTS_TOKEN", ""
        )
        if not forge and (
            len(token) < 32
            or not hmac.compare_digest(
                self.path.encode(),
                (("/audiobookshelf/" if audiobookshelf else "/komodo/") + token).encode(),
            )
        ):
            self.reply(401)
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= (1024 * 1024 if forge else MAX_BYTES):
                self.reply(413)
                return
            body = self.rfile.read(length)
            if forge and not authentic(
                body,
                self.headers.get("X-Gitea-Signature", ""),
                os.environ.get("GOTIFY_GITEA_SECRET", ""),
            ):
                self.reply(401)
                return
            payload = json.loads(body)
            if audiobookshelf:
                self.server.audiobookshelf_delivery.deliver(payload)
            elif forge:
                converted = convert_forge(
                    payload,
                    self.headers.get("X-Gitea-Event", ""),
                    os.environ.get("WOODPECKER_PUBLIC_URL", ""),
                )
                if converted:
                    message, key = converted
                    self.server.delivery.deliver(
                        payload, converter=lambda _payload: message, key=key
                    )
            else:
                self.server.delivery.deliver(payload)
        except (ValueError, TypeError, KeyError):
            self.reply(400)
            return
        except (HTTPError, URLError, TimeoutError, OSError, sqlite3.Error):
            self.reply(502)
            return
        self.reply(204)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.delivery = Delivery("/state/delivered.db", send)
    if os.environ.get("GOTIFY_AUDIOBOOKSHELF_SECRET"):
        from audiobookshelf_events import WindowDelivery

        server.audiobookshelf_delivery = WindowDelivery("/state/audiobookshelf.db", send)
    server.serve_forever()
