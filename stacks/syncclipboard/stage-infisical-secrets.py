#!/usr/bin/env python3
"""Stage only SyncClipboard credentials, without displaying their values."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def stage(args):
    if not args.domain.startswith("https://"):
        raise ValueError("HTTPS is required")
    target = args.output
    if target.is_symlink() or (target.exists() and not args.refresh):
        raise ValueError("Existing credentials require explicit refresh")
    common = ["--projectId", args.project_id, "--env", args.env, "--path", args.path,
              "--domain", args.domain, "--silent"]
    if args.profile:
        common += ["--profile", args.profile]
    values = {}
    for key in ("SYNCCLIPBOARD_USERNAME", "SYNCCLIPBOARD_PASSWORD"):
        result = subprocess.run(["infisical", "secrets", "get", key, "--plain", *common],
                                check=True, capture_output=True, text=True)
        value = result.stdout.strip()
        if not value or any(c in value for c in "\r\n\x00"):
            raise ValueError("Missing or invalid credential")
        # Double-quoted dotenv values; prevent interpolation or syntax injection.
        value = value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$")
        values[key] = value
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".syncclipboard-", dir=target.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write("".join(f'{key}="{value}"\n' for key, value in values.items()))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--profile")
    parser.add_argument("--env", default="prod")
    parser.add_argument("--path", default="/")
    parser.add_argument("--output", type=Path, default=Path("secrets.env"))
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    try:
        stage(args)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Credential staging failed; check CLI login, project and output permissions.", file=sys.stderr)
        return 1
    print("Staged two credentials privately; no containers changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
