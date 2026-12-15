#!/usr/bin/env python3
"""Stage the publisher broker's credential files from Infisical without deploying them."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

# Infisical key -> broker file name. Settings such as GHCR_USERNAME and
# GITHUB_APP_ID stay in the broker's config.json and are only cross-checked.
FILES = {
    "GHCR_TOKEN": "ghcr-token",
    "GITHUB_APP_PRIVATE_KEY": "github-app.pem",
    "WOODPECKER_PUBLIC_KEY": "woodpecker-public.pem",
}
SETTINGS = {"GHCR_USERNAME": "ghcr_username", "GITHUB_APP_ID": "github_app_id"}
PLACEHOLDER = "REPLACE_ME"


def fetch(args):
    command = ["infisical", "--domain=" + args.domain, "--telemetry=false", "--silent"]
    if args.profile:
        command.append("--profile=" + args.profile)
    result = subprocess.run(command + [
        "sm", "export", "--projectId=" + args.project_id, "--env=prod",
        "--path=" + args.path, "--format=json", "--expand=false", "--include-imports=false",
    ], capture_output=True, timeout=120, check=True)
    rows = json.loads(result.stdout)
    values = {row["key"]: row["value"] for row in rows}
    if len(rows) != len(values) or not set(FILES) <= set(values) or not set(values) <= set(FILES) | set(SETTINGS):
        raise ValueError("unexpected broker key set")
    for key, value in values.items():
        if not isinstance(value, str) or not value or value == PLACEHOLDER or "\x00" in value:
            raise ValueError("broker values must be filled in")
        if key not in ("GITHUB_APP_PRIVATE_KEY", "WOODPECKER_PUBLIC_KEY") and any(c in value for c in "\r\n"):
            raise ValueError("single-line broker values must not contain newlines")
    return values


def stage(args):
    parent = args.output.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("output parent must be owner-only")
    values = fetch(args)
    os.mkdir(args.output, 0o700)  # refuses an existing directory
    try:
        for key, name in FILES.items():
            fd = os.open(args.output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(values[key].encode())
                stream.flush()
                os.fsync(stream.fileno())
    except BaseException:
        for name in FILES.values():
            (args.output / name).unlink(missing_ok=True)
        args.output.rmdir()
        raise
    return values


def compare(values, staged, live):
    """Report which staged files and settings differ from the live broker, never values."""
    report = {}
    for name in FILES.values():
        current = live / name
        report[name] = ("missing" if not current.is_file() else
                        "same" if hashlib.sha256(current.read_bytes()).digest()
                        == hashlib.sha256((staged / name).read_bytes()).digest() else "differs")
    config = live / "config.json"
    if config.is_file():
        settings = json.loads(config.read_text())
        for key, field in SETTINGS.items():
            if key in values:
                report[field] = "same" if str(settings.get(field)) == values[key] else "differs"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--path", default="/publisher-broker")
    parser.add_argument("--output", required=True, type=Path, help="new directory to create")
    parser.add_argument("--compare", type=Path, help="live broker private directory to compare against")
    args = parser.parse_args()
    try:
        if not args.domain.startswith("https://"):
            raise ValueError("HTTPS is required")
        values = stage(args)
        report = compare(values, args.output, args.compare) if args.compare else None
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("Staging failed. Check CLI login, project, folder, keys and output permissions.", file=sys.stderr)
        return 1
    print("Staged broker files privately. No broker files or containers changed.")
    if report:
        for name, state in report.items():
            print(f"  {name}: {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
