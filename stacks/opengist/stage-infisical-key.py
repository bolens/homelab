#!/usr/bin/env python3
"""Stage OpenGist's existing binary key from Infisical without deploying it."""

import argparse
import base64
import binascii
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

KEY = "OPENGIST_SECRET_KEY_BASE64"


def decode_export(rows):
    allowed = {KEY, "OG_OIDC_SECRET", "OG_GITEA_SECRET"}
    if not isinstance(rows, list):
        raise ValueError("expected a secret list")
    values = {row["key"]: row["value"] for row in rows}
    if len(values) != len(rows) or KEY not in values or set(values) - allowed:
        raise ValueError("expected the binary key and supported OAuth secrets only")
    value = values[KEY]
    if not isinstance(value, str):
        raise ValueError("key must be base64 text")
    decoded = base64.b64decode(value, validate=True)
    if len(decoded) != 32 or base64.b64encode(decoded).decode("ascii") != value:
        raise ValueError("expected a canonical base64-encoded 32-byte key")
    return decoded


def stage(args):
    parent = args.output.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("output directory must be owner-only")
    command = ["infisical", "--domain=" + args.domain, "--telemetry=false", "--silent"]
    if args.profile:
        command.append("--profile=" + args.profile)
    result = subprocess.run(command + [
        "sm", "export", "--projectId=" + args.project_id, "--env=prod", "--path=/",
        "--format=json", "--expand=false", "--include-imports=false",
    ], capture_output=True, timeout=120, check=True)
    value = decode_export(json.loads(result.stdout))
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(value)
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
    except (OSError, ValueError, KeyError, TypeError, binascii.Error, subprocess.SubprocessError):
        print("Staging failed. Check CLI login, project, TLS, key encoding and output permissions.", file=sys.stderr)
        return 1
    print("Staged the binary key privately. No deployment files or containers changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
