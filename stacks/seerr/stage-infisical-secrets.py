#!/usr/bin/env python3
"""Stage Seerr configuration secrets from Infisical without changing the application."""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

PATHS = {
    "SEERR_SESSION_SECRET": ("sessionSecret",),
    "SEERR_VAPID_PRIVATE_KEY": ("vapidPrivate",),
    "SEERR_API_KEY": ("main", "apiKey"),
    "SEERR_TAUTULLI_API_KEY": ("tautulli", "apiKey"),
    "SEERR_RADARR_API_KEY": ("radarr", 0, "apiKey"),
    "SEERR_SONARR_API_KEY": ("sonarr", 0, "apiKey"),
    "SEERR_GOTIFY_TOKEN": ("notifications", "agents", "gotify", "options", "token"),
}
REQUIRED = {"SEERR_SESSION_SECRET", "SEERR_VAPID_PRIVATE_KEY", "SEERR_API_KEY"}


def validate(values):
    if not isinstance(values, dict) or not REQUIRED <= set(values) or not set(values) <= set(PATHS):
        raise ValueError("unexpected Seerr secret keys")
    if any(not isinstance(value, str) or not value or any(c in value for c in "\r\n\x00")
           for value in values.values()):
        raise ValueError("expected nonempty single-line secrets")


def stage(args):
    info = args.output.parent.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("output directory must be owner-only")
    command = ["infisical", "--domain=" + args.domain, "--telemetry=false", "--silent"]
    if args.profile:
        command.append("--profile=" + args.profile)
    result = subprocess.run(command + ["sm", "export", "--projectId=" + args.project_id,
                            "--env=prod", "--path=/", "--format=json", "--expand=false",
                            "--include-imports=false"], capture_output=True, timeout=120, check=True)
    rows = json.loads(result.stdout)
    values = {row["key"]: row["value"] for row in rows}
    if len(rows) != len(values):
        raise ValueError("duplicate keys")
    validate(values)
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "w") as stream:
            json.dump(values, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        args.output.unlink()
        raise


def check_settings(cache, settings):
    """Refuse a stale cache instead of overwriting application-managed secrets."""
    validate(cache)
    for key, value in cache.items():
        current = settings
        for segment in PATHS[key]:
            current = current[segment]
        if current != value:
            raise ValueError("cache differs from application settings; review rotation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id")
    parser.add_argument("--domain")
    parser.add_argument("--profile")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-cache", type=Path)
    parser.add_argument("--settings", type=Path)
    args = parser.parse_args()
    try:
        if args.check_cache:
            if not args.settings:
                raise ValueError("settings required")
            check_settings(json.loads(args.check_cache.read_text()), json.loads(args.settings.read_text()))
        else:
            if not args.project_id or not args.domain or not args.domain.startswith("https://") or not args.output:
                raise ValueError("project, HTTPS domain and output required")
            stage(args)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("Seerr secret check failed. Review CLI access, keys, permissions and settings privately.", file=sys.stderr)
        return 1
    print("Seerr secrets verified privately. Application settings and containers are unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
