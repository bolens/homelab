"""Fetch the scoped LiteLLM tool keys into a private restart cache."""

import argparse
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

KEYS = ("LITELLM_SEARCH_API_KEY", "LITELLM_RERANK_API_KEY")


def stage(project_id, output):
    command = [
        "infisical", "secrets", "get", *KEYS, "--projectId", project_id,
        "--env", "prod", "--path", "/", "--output", "json", "--silent", "--telemetry=false",
    ]
    result = subprocess.run(command, capture_output=True, check=True, timeout=60)
    values = {row["secretKey"]: row["secretValue"] for row in json.loads(result.stdout)}
    if not all(re.fullmatch(r"sk-[A-Za-z0-9_-]{16,}", values.get(name, "")) for name in KEYS):
        raise ValueError("Both scoped LiteLLM keys must be present in Infisical")
    output.parent.mkdir(mode=0o700, exist_ok=True)
    info = output.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("The output directory must be private and owned by the caller")

    body = "".join(f"{name}={values[name]}\n" for name in KEYS)
    with tempfile.NamedTemporaryFile(mode="w", dir=output.parent) as candidate:
        candidate.write(body)
        candidate.flush()
        try:
            os.link(candidate.name, output)
        except FileExistsError:
            info = output.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError("The existing cache must be private and owned by the caller") from None
            if output.read_text() != body:
                raise ValueError("The existing cache differs from Infisical. Coordinate rotation first") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        stage(args.project_id, args.output)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        if type(error) is ValueError:
            parser.exit(1, f"{error}\n")
        parser.exit(1, "Unable to stage the tool keys. Check Infisical access and cache permissions.\n")
    print("Staged both scoped LiteLLM credentials in the private restart cache.")
