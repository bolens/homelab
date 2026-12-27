#!/usr/bin/env python3
"""Stage only ConvertX's JWT_SECRET from Infisical, without replacing a live file."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request


class RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("API redirects are not allowed")


def load_config(path: Path) -> dict:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "r", encoding="utf-8") as stream:
        mode = os.fstat(stream.fileno())
        if not stat.S_ISREG(mode.st_mode) or mode.st_uid != os.getuid() or mode.st_mode & 0o077:
            raise ValueError("credentials must be an owner-only regular file")
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("credentials must be a JSON object")
    required = ("url", "project_id", "environment", "secret_path", "client_id", "client_secret")
    if any(not isinstance(config.get(key), str) or not config[key] for key in required):
        raise ValueError("missing credential configuration fields")
    url = urllib.parse.urlsplit(config["url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
        raise ValueError("use an HTTPS origin without credentials, path or query")
    if not config["secret_path"].startswith("/"):
        raise ValueError("secret_path must be absolute")
    config["url"] = config["url"].rstrip("/")
    return config


def request_json(opener, url: str, *, payload=None, token=None) -> dict:
    headers = {
        "Accept": "application/json",
        "User-Agent": "homelab-infisical-secret-delivery/1.0",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, data=body, headers=headers)
    with opener.open(request, timeout=20) as response:
        if response.status != 200:
            raise ValueError("unexpected API status")
        data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ValueError("API response exceeds limit")
        result = json.loads(data)
        if not isinstance(result, dict):
            raise ValueError("unexpected API response")
        return result


def fetch_secret(config: dict, opener=None) -> str:
    if opener is None:
        opener = urllib.request.build_opener(RefuseRedirect())
    auth = request_json(opener, config["url"] + "/api/v1/auth/universal-auth/login", payload={
        "clientId": config["client_id"], "clientSecret": config["client_secret"]
    })
    token = auth.get("accessToken")
    if not isinstance(token, str) or not token or any(c in token for c in "\r\n"):
        raise ValueError("missing access token")
    query = urllib.parse.urlencode({
        "workspaceId": config["project_id"], "environment": config["environment"],
        "secretPath": config["secret_path"], "type": "shared",
        "expandSecretReferences": "false", "include_imports": "false"
    })
    result = request_json(opener, config["url"] + "/api/v3/secrets/raw/JWT_SECRET?" + query, token=token)
    secret = result.get("secret", {})
    if not isinstance(secret, dict):
        raise ValueError("unexpected secret response")
    value = secret.get("secretValue")
    if secret.get("secretKey") != "JWT_SECRET" or not isinstance(value, str) or len(value) < 32:
        raise ValueError("JWT_SECRET is missing or shorter than 32 characters")
    # Compose raw env_file preserves $, quotes and #. Restrict line boundaries.
    if any(ord(c) < 32 or ord(c) > 126 for c in value) or value != value.strip():
        raise ValueError("JWT_SECRET must be one printable ASCII line without surrounding whitespace")
    return value


def write_candidate(path: Path, value: str) -> None:
    parent = path.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("output directory must be owner-only")
    # O_EXCL rejects existing destinations, including symlinks. Never truncate.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write("JWT_SECRET=" + value + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        config = load_config(args.credentials)
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("destination already exists")
        value = fetch_secret(config)
        write_candidate(args.output, value)
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError):
        # Never print HTTP bodies, exception strings, config, URLs or values.
        print("Secret staging failed. Check credentials, TLS, permissions, secret format and destination.", file=sys.stderr)
        return 1
    print("Staged JWT_SECRET privately. No deployed files changed and no containers started.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
