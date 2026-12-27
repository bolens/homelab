#!/usr/bin/env python3
"""Create a private Compose environment candidate from an Infisical stack project."""

import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

REQUIRED = {
    "copyparty": {"COPYPARTY_ADMIN_PASSWORD"},
    "frigate": {"FRIGATE_JWT_SECRET"},
    "recyclarr": {"RECYCLARR_SONARR_API_KEY", "RECYCLARR_RADARR_API_KEY"},
    "gramps-web": {"GRAMPSWEB_SECRET_KEY"},
    "speedtest-tracker": {"APP_KEY"},
}
OPTIONAL = {
    "frigate": {
        "FRIGATE_RTSP_USER", "FRIGATE_RTSP_PASSWORD",
        "FRIGATE_MQTT_USER", "FRIGATE_MQTT_PASSWORD",
    },
}


def stage(args):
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
    required = REQUIRED[args.stack]
    permitted = required | OPTIONAL.get(args.stack, set())
    if len(rows) != len(values) or not (required <= values.keys() <= permitted):
        raise ValueError("Infisical returned a missing, unexpected or duplicate key.")
    for value in values.values():
        if (not isinstance(value, str) or not value or "change_me" in value
                or any(character in value for character in "\r\n\0")):
            raise ValueError("Infisical returned an invalid credential.")
    lines = []
    for key, value in sorted(values.items()):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$")
        lines.append(f'{key}="{escaped}"\n')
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
    parser.add_argument("stack", choices=sorted(REQUIRED))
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
