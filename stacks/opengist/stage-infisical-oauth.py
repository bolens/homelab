#!/usr/bin/env python3
"""Fetch OpenGist OAuth secrets into a new private cache without deploying it."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

KEYS = frozenset({
    "OG_OIDC_SECRET", "OG_GITEA_SECRET",
})


def stage(args):
    parent = args.output.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("output directory must be owner-only")
    command = ["infisical", "--domain=" + args.domain, "--telemetry=false", "--silent"]
    if args.profile:
        command.append("--profile=" + args.profile)
    result = subprocess.run(command + [
        "sm", "export", "--projectId=" + args.project_id, "--env=prod",
        "--path=/", "--format=json", "--expand=false", "--include-imports=false",
    ], capture_output=True, timeout=120, check=True)
    rows = json.loads(result.stdout)
    values = {row["key"]: row["value"] for row in rows}
    if len(rows) != len(values) or (not (set(values) & KEYS) or "OPENGIST_SECRET_KEY_BASE64" not in values or set(values) - KEYS - {"OPENGIST_SECRET_KEY_BASE64"}):
        raise ValueError("expected the binary key and supported OAuth secrets")
    values.pop("OPENGIST_SECRET_KEY_BASE64")
    if any(not isinstance(v, str) or not v or any(c in v for c in "\r\n\x00")
           for v in values.values()):
        raise ValueError("credentials must be nonempty single-line values")
    body = "".join(k + "=" + values[k] + "\n" for k in sorted(values)).encode()
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        args.output.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if not args.domain.startswith("https://"):
            raise ValueError("HTTPS is required")
        stage(args)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("Staging failed. Check CLI login, project, TLS, keys and output permissions.", file=sys.stderr)
        return 1
    print("Staged OAuth secrets privately. No deployment files or containers changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
