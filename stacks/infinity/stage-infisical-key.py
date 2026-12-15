#!/usr/bin/env python3
"""Stage Infinity's production API key for unattended Docker restarts."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile


def stage(project_id, profile):
    key = "INFINITY_API_KEY"
    command = [
        "infisical", "secrets", "get", key, "--projectId", project_id,
        "--env", "prod", "--path", "/", "--output", "json", "--silent", "--telemetry=false",
    ]
    if profile:
        command.extend(["--profile", profile])
    result = subprocess.run(command, capture_output=True, check=True, timeout=60)
    rows = json.loads(result.stdout)
    values = [row["secretValue"] for row in rows if row["secretKey"] == key]
    if len(values) != 1 or not isinstance(values[0], str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,}", values[0]):
        raise ValueError("Expected one URL-safe INFINITY_API_KEY of at least 32 characters")

    directory = Path(__file__).resolve().parent / ".secrets"
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("The .secrets directory must be private and owned by the caller")

    destination = directory / "infisical.env"
    body = f"{key}={values[0]}\n"
    with tempfile.NamedTemporaryFile(mode="w", dir=directory) as candidate:
        candidate.write(body)
        candidate.flush()
        try:
            os.link(candidate.name, destination)
        except FileExistsError:
            info = destination.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError("The existing Infinity cache must be private and owned by the caller") from None
            if destination.read_text() != body:
                raise ValueError("The existing cache differs from Infisical. Coordinate key rotation first") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("--profile")
    args = parser.parse_args()
    try:
        stage(args.project_id, args.profile)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        if type(error) is ValueError:
            parser.exit(1, f"{error}\n")
        parser.exit(1, "Could not stage the Infinity key. Review Infisical access and the cache privately.\n")
    print("Infinity's Infisical key is staged in the private restart cache.")
