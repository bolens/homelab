#!/usr/bin/env python3
"""Cover CI errors that do not produce forge commit statuses."""

import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from urllib.parse import quote
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from forge_events import convert_forge
from komodo_bridge import Delivery, send


def get(path):
    req = Request(
        "http://woodpecker-server:8000/api" + path,
        headers={"Authorization": "Bearer " + os.environ["WOODPECKER_NOTIFY_TOKEN"]},
    )
    with urlopen(req, timeout=15) as response:
        return json.load(response)


def terminal_event(repo, pipeline, since, origin):
    if pipeline.get("status") not in {"failure", "error"}:
        return None
    if pipeline.get("finished", 0) < since:
        return None
    return convert_forge(
        {
            "repository": {
                "id": int(repo["forge_remote_id"]),
                "full_name": repo["full_name"],
            },
            "state": pipeline["status"],
            "context": "ci/woodpecker/api/pipeline",
            "target_url": f"{origin}/repos/{repo['id']}/pipeline/{pipeline['number']}",
        },
        "status",
        origin,
    )


def poll(delivery, since, origin):
    # This endpoint returns all active repositories visible to the token owner.
    repos = get("/user/repos")
    if not isinstance(repos, list) or len(repos) > 10000:
        raise ValueError("invalid repository response")
    # Include a day of queued/running work while filtering by completion below.
    # Compiler errors occur at creation and are always inside this window.
    after = datetime.fromtimestamp(max(0, since - 86400), timezone.utc).isoformat()
    after = quote(after, safe="")
    for repo in repos:
        if not repo.get("active"):
            continue
        for page in range(1, 201):
            pipelines = get(
                f"/repos/{int(repo['id'])}/pipelines?page={page}&perPage=50&after={after}"
            )
            if not isinstance(pipelines, list):
                raise ValueError("invalid pipeline response")
            for pipeline in pipelines:
                result = terminal_event(repo, pipeline, since, origin)
                if result:
                    message, key = result
                    delivery.deliver(
                        pipeline, converter=lambda _payload: message, key=key
                    )
            if len(pipelines) < 50:
                break
        else:
            raise ValueError("pipeline pagination limit exceeded")


if __name__ == "__main__":
    delivery = Delivery("/state/delivered.db", send)
    delivery.db.execute(
        "CREATE TABLE IF NOT EXISTS poll_settings (name TEXT PRIMARY KEY, value INTEGER)"
    )
    delivery.db.execute(
        "INSERT OR IGNORE INTO poll_settings VALUES ('initial_since', ?)",
        (int(time.time()),),
    )
    delivery.db.commit()
    initial_since = delivery.db.execute(
        "SELECT value FROM poll_settings WHERE name='initial_since'"
    ).fetchone()[0]
    origin = os.environ["WOODPECKER_PUBLIC_URL"].rstrip("/")
    while True:
        try:
            checkpoint = delivery.db.execute(
                "SELECT value FROM poll_settings WHERE name='last_success'"
            ).fetchone()
            since = (
                max(initial_since, checkpoint[0] - 300) if checkpoint else initial_since
            )
            started = int(time.time())
            poll(delivery, since, origin)
            delivery.db.execute(
                "INSERT OR REPLACE INTO poll_settings VALUES ('last_success', ?)",
                (started,),
            )
            delivery.db.commit()
            Path("/state/woodpecker-poll-health").touch()
        except (
            HTTPError,
            URLError,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            sqlite3.Error,
        ):
            print(
                "Woodpecker notification poll failed; retrying in 30 seconds.",
                flush=True,
            )
        time.sleep(30)
