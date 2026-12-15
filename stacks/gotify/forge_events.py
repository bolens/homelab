"""Filter signed Gitea activity, including Woodpecker commit statuses."""

import hashlib
import hmac
import json
import re
from urllib.parse import urlsplit


def authentic(body, signature, secret):
    return len(secret) >= 32 and hmac.compare_digest(
        signature, hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    )


def convert_forge(payload, event, woodpecker_url):
    """Return a minimal message and semantic identity, or ignore noisy events."""
    if not isinstance(payload, dict):
        raise ValueError("invalid payload")
    if event not in {"release", "pull_request", "status"}:
        return None
    repo = payload.get("repository")
    if not isinstance(repo, dict) or not isinstance(repo.get("id"), int):
        raise ValueError("invalid repository")
    name = repo.get("full_name")
    if not isinstance(name, str) or not name or len(name) > 256:
        raise ValueError("invalid repository name")
    action = payload.get("action")
    if event == "status":
        state = payload.get("state")
        if state not in {"failure", "error"}:
            return None
        context = payload.get("context", "")
        if not isinstance(context, str) or not context.startswith("ci/woodpecker/"):
            return None
        target = urlsplit(payload.get("target_url", ""))
        origin = urlsplit(woodpecker_url)
        if not origin.netloc or (target.scheme, target.netloc) != (
            origin.scheme,
            origin.netloc,
        ):
            return None
        match = re.fullmatch(
            r"(/repos/([0-9]+)/pipeline/([0-9]+))(?:/[0-9]+)?/?", target.path
        )
        if not match:
            return None
        # All failed workflows/status updates in a pipeline share one alert.
        url = f"{origin.scheme}://{origin.netloc}{match[1]}"
        identity = ["woodpecker", repo["id"], match[1], "failed"]
        message = {
            "title": f"Woodpecker failed: {name} #{match[3]}",
            "message": f"CI pipeline failed for {name}. Review the pipeline: {url}",
            "priority": 7,
            "_channel": "woodpecker",
        }
    else:
        obj = payload.get(event)
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), int):
            raise ValueError("invalid activity")
        if event == "release":
            if action != "published":
                return None
            detail = obj.get("tag_name", "release")
        else:
            if action == "closed" and obj.get("merged") is True:
                action = "merged"
            if action not in {"opened", "reopened", "merged"}:
                return None
            detail = f"PR #{obj.get('number', payload.get('number', '?'))}"
        if not isinstance(detail, str) or len(detail) > 256:
            raise ValueError("invalid activity name")
        identity = ["gitea", event, repo["id"], obj["id"], action]
        if action == "reopened":
            # Reopening the same PR later is a new event, retries are not.
            identity.append(obj.get("updated_at"))
        message = {
            "title": f"Gitea {event} {action}: {name}",
            "message": f"{detail} {action} in {name}.",
            "priority": 3,
            "_channel": "gitea",
        }
    key = hashlib.sha256(
        json.dumps(identity, separators=(",", ":")).encode()
    ).hexdigest()
    return message, key
