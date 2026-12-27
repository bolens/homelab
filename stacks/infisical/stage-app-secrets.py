#!/usr/bin/env python3
"""Stage a new private Mealie or Linkding cache without replacing deployed files."""

import argparse
import os
from pathlib import Path
import re
import runpy
import stat
import sys
import urllib.parse
import urllib.request

support = runpy.run_path(str(Path(__file__).with_name("stage-convertx-secret.py")))
KEYS = {
    "mealie": ("MEALIE_SECRET", "MEALIE_SESSION_SECRET", "OIDC_CLIENT_SECRET"),
    "linkding": ("LD_SUPERUSER_PASSWORD", "OIDC_RP_CLIENT_SECRET"),
}


def stage(app, credentials, output):
    config = support["load_config"](credentials)
    parent = output.parent.lstat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("Cache parent must be an owner-only directory")
    opener = urllib.request.build_opener(support["RefuseRedirect"]())
    request = support["request_json"]
    auth = request(opener, config["url"] + "/api/v1/auth/universal-auth/login", payload={
        "clientId": config["client_id"], "clientSecret": config["client_secret"],
    })
    token = auth["accessToken"]
    if not isinstance(token, str) or not token or any(c in token for c in "\r\n"):
        raise ValueError("Invalid access token")
    query = urllib.parse.urlencode({
        "workspaceId": config["project_id"], "environment": config["environment"],
        "secretPath": config["secret_path"], "type": "shared",
        "expandSecretReferences": "false", "include_imports": "false",
    })
    values = {}
    for key in KEYS[app]:
        secret = request(opener, config["url"] + "/api/v3/secrets/raw/" + key + "?" + query, token=token)["secret"]
        value = secret["secretValue"]
        if secret["secretKey"] != key or not isinstance(value, str) or not value:
            raise ValueError("Missing app secret")
        if value != value.strip() or any(ord(c) < 32 or ord(c) > 126 for c in value):
            raise ValueError("Secrets must be single printable ASCII lines")
        if key.startswith("MEALIE_") and not re.fullmatch("[0-9a-f]{64}", value):
            raise ValueError("Preserve the generated Mealie signing-file format")
        values[key] = value
    # mkdir refuses existing files, directories and symlinks. Fetching does not
    # replace the deployed cache. The operator verifies and installs candidates.
    output.mkdir(mode=0o700)
    if app == "mealie":
        files = {".secret": values["MEALIE_SECRET"], ".session_secret": values["MEALIE_SESSION_SECRET"],
                 "oauth.env": "OIDC_CLIENT_SECRET=" + values["OIDC_CLIENT_SECRET"] + "\n"}
    else:
        files = {"oauth.env": "".join(k + "=" + values[k] + "\n" for k in KEYS[app])}
    for name, value in files.items():
        fd = os.open(output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", choices=KEYS, required=True)
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        stage(args.app, args.credentials, args.output)
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError):
        print("Staging refused. Check scoped credentials, permissions, TLS and secret format. Deployed cache unchanged.", file=sys.stderr)
        return 1
    print("Staged a new private app cache. Verify original signing values before installation. No containers changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
