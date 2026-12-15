#!/usr/bin/env python3
"""Stage NetBird's two server keys from Infisical into a new private config."""

import argparse
import base64
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

import yaml

KEYS = {"NETBIRD_AUTH_SECRET", "NETBIRD_STORE_ENCRYPTION_KEY"}


def stage(args):
    parent = args.output.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("output directory must be owner-only")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", args.hostname):
        raise ValueError("hostname must be a DNS name")
    if not args.domain.startswith("https://"):
        raise ValueError("Infisical requires HTTPS")
    result = subprocess.run([
        "infisical", "--domain=" + args.domain, "--silent", "--telemetry=false",
        "sm", "export", "--projectId=" + args.project_id, "--env=prod", "--path=/",
        "--format=json", "--expand=false", "--include-imports=false",
    ], capture_output=True, timeout=120, check=True)
    rows = json.loads(result.stdout)
    values = {row["key"]: row["value"] for row in rows}
    if len(values) != len(rows) or not KEYS <= values.keys():
        raise ValueError("missing or duplicate server keys")
    for key in KEYS:
        if len(base64.b64decode(values[key], validate=True)) != 32:
            raise ValueError("server keys must encode 32 bytes")
    config = yaml.safe_load(args.template.read_text())
    server = config["server"]
    origin = "https://" + args.hostname
    server["exposedAddress"] = origin + ":443"
    server["authSecret"] = values["NETBIRD_AUTH_SECRET"]
    server["store"]["encryptionKey"] = values["NETBIRD_STORE_ENCRYPTION_KEY"]
    server["auth"]["issuer"] = origin + "/oauth2"
    server["auth"]["dashboardRedirectURIs"] = [origin + "/nb-auth", origin + "/nb-silent-auth"]
    body = yaml.safe_dump(config, sort_keys=False).encode()
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        args.output.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--domain", required=True)
    parser.add_argument("--hostname", required=True)
    parser.add_argument("--template", type=Path, default=Path(__file__).with_name("config.yaml.example"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        stage(args)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, yaml.YAMLError):
        print("Staging failed. Check login, project, key format and private output path.", file=sys.stderr)
        return 1
    print("Staged NetBird config privately. No deployment or key rotation performed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
