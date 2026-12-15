#!/usr/bin/env python3
"""Stage Infisical DEEMIX_ARL as a new private Deemix native login file."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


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
    if len(rows) != len(values) or set(values) != {"DEEMIX_ARL"}:
        raise ValueError("expected exactly DEEMIX_ARL")
    arl = values["DEEMIX_ARL"]
    if not isinstance(arl, str) or not arl or any(c in arl for c in "\r\n\x00"):
        raise ValueError("ARL must be a nonempty single-line value")
    body = (json.dumps({"arl": arl}, indent=2) + "\n").encode()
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
        print("Staging failed. Check CLI login, project, TLS, DEEMIX_ARL and output permissions.", file=sys.stderr)
        return 1
    print("Staged private native login.json. No application files or containers changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
