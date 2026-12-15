"""Restricted Audiobookshelf payloads, with a five-minute retry window."""

import hashlib
import json
import sqlite3
import threading
import time

EVENTS = {
    "abs://backup-failed": "Audiobookshelf backup failed",
    "abs://rss-disabled": "Audiobookshelf podcast downloads disabled",
}


def convert(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("urls"), list):
        raise ValueError("invalid payload")
    urls = payload["urls"]
    if len(urls) != 1 or not isinstance(urls[0], str) or urls[0] not in EVENTS:
        raise ValueError("unsupported destination")
    title = payload.get("title")
    if title not in (EVENTS[urls[0]], "TEST: " + EVENTS[urls[0]]):
        raise ValueError("unsupported event")
    body = payload.get("body")
    if not isinstance(body, str) or not 0 < len(body) <= 1024:
        raise ValueError("invalid body")
    return {"title": title, "message": body, "priority": 5, "_channel": "audiobookshelf"}


class WindowDelivery:
    """ABS supplies no event ID. Suppress identical retries for five minutes.

    Later identical failures remain reportable. No destination URL is followed.
    """

    def __init__(self, path, send, clock=time.time):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS recent (key TEXT PRIMARY KEY, sent REAL)")
        self.lock = threading.Lock()
        self.send = send
        self.clock = clock

    def deliver(self, payload):
        message = convert(payload)
        key = hashlib.sha256(json.dumps(message, sort_keys=True).encode()).hexdigest()
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                now = self.clock()
                row = self.db.execute("SELECT sent FROM recent WHERE key=?", (key,)).fetchone()
                if row and now - row[0] < 300:
                    self.db.rollback()
                    return
                self.send(message)
                self.db.execute("DELETE FROM recent WHERE sent < ?", (now - 300,))
                self.db.execute("INSERT OR REPLACE INTO recent VALUES (?,?)", (key, now))
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise
