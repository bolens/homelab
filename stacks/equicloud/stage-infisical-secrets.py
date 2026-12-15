#!/usr/bin/env python3
"""Stage EquiCloud credentials in a new owner-only raw Compose env file."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import urllib.parse

REQUIRED = {"DISCORD_CLIENT_ID", "DISCORD_CLIENT_SECRET", "DISCORD_ALLOWED_USER_IDS"}


def stage(args):
    origin = urllib.parse.urlsplit(args.domain)
    if origin.scheme != "https" or not origin.hostname or origin.username or origin.password:
        raise ValueError("An HTTPS Infisical endpoint without embedded credentials is required.")
    directory = args.output.parent.lstat()
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
            or directory.st_mode & 0o077):
        raise ValueError("Output directory must be owned by the current user and mode 0700.")
    command = ["infisical", "--domain=" + args.domain, "--telemetry=false", "--silent"]
    if args.profile:
        command.append("--profile=" + args.profile)
    result = subprocess.run(
        command + [
            "sm", "export", "--projectId=" + args.project_id, "--env=prod", "--path=/",
            "--format=json", "--expand=false", "--include-imports=false",
        ],
        capture_output=True, check=True, timeout=90,
    )
    rows = json.loads(result.stdout)
    values = {row["key"]: row["value"] for row in rows}
    required = REQUIRED
    permitted = required
    if len(rows) != len(values) or not (required <= values.keys() <= permitted):
        raise ValueError("Infisical returned a missing, unexpected or duplicate key.")
    for value in values.values():
        placeholders = ("change_me", "your_discord", "replace_me")
        if (not isinstance(value, str) or not value
                or any(marker in value.lower() for marker in placeholders)
                or any(character in value for character in "\r\n\0")):
            raise ValueError("Infisical returned an invalid credential.")
    for key in ("DISCORD_CLIENT_ID", "DISCORD_ALLOWED_USER_IDS"):
        parts = values[key].split(",")
        if (key == "DISCORD_CLIENT_ID" and len(parts) != 1) or any(
            not item.strip().isdigit() or not 17 <= len(item.strip()) <= 20 for item in parts
        ):
            raise ValueError("Discord identifiers must be numeric snowflakes.")
    if len(values["DISCORD_CLIENT_SECRET"]) < 16:
        raise ValueError("Invalid Discord client secret.")
    lines = []
    for key, value in sorted(values.items()):
        lines.append(f"{key}={value}\n")
    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.writelines(lines)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        args.output.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        stage(args)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        print("Could not stage credentials. Verify project access, key names and output permissions.", file=sys.stderr)
        return 1
    print("Staged credentials in a new owner-only file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
