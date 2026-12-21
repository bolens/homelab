"""Refresh official NetBird pins without regenerating the customized stack."""

import argparse
import difflib
import json
from pathlib import Path
import re
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
DIGEST = r"sha256:[0-9a-f]{64}"


def fetch(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def resolve(repo, requested=None):
    base = f"https://hub.docker.com/v2/repositories/netbirdio/{repo}/tags/"
    prefix = "v" if repo == "dashboard" else ""
    pattern = prefix + VERSION
    if requested is not None and not re.fullmatch(pattern, requested):
        raise ValueError(f"Expected stable {repo} tag like {prefix}1.2.3")
    tag = requested or "latest"
    row = fetch(base + tag)
    digest = row["digest"]
    if row["name"] != tag or not re.fullmatch(DIGEST, digest):
        raise ValueError(f"Invalid registry response for {repo}:{tag}")
    if not requested:
        rows = fetch(base + "?page_size=100&name=" + prefix)["results"]
        matches = [r["name"] for r in rows if r["digest"] == digest
                   and re.fullmatch(pattern, r["name"])]
        if len(matches) != 1:
            raise ValueError(f"No unique stable tag for {repo}:latest. Specify a version.")
        tag = matches[0]
    return tag, digest


def update(root, server, dashboard, write=False):
    compose = root / "docker-compose.yml"
    readme = root / "README.md"
    original = compose.read_text()
    updated = original
    for repo, (tag, digest) in (("netbird-server", server), ("dashboard", dashboard)):
        pattern = rf"^( +image: netbirdio/{repo}:)(?:latest|v?{VERSION})@{DIGEST}(?= *($|#))"
        updated, count = re.subn(pattern, rf"\g<1>{tag}@{digest}", updated, flags=re.M)
        if count != 1:
            raise ValueError(f"Expected one official {repo} image pin. Review Compose manually.")

    docs = readme.read_text()
    summary = f"The maintained images are NetBird server **{server[0]}** and dashboard **{dashboard[0]}**,"
    revised, count = re.subn(
        rf"^The maintained images are NetBird server \*\*{VERSION}\*\* and dashboard \*\*v{VERSION}\*\*,$",
        summary, docs, flags=re.M)
    if count != 1:
        raise ValueError("Review the README image summary manually.")
    if updated == original and revised == docs:
        print("NetBird pins are current for the selected versions.")
        return
    for path, before, after in ((compose, original, updated), (readme, docs, revised)):
        if before != after:
            print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                               path.name, path.name, n=0)), end="")
            if write:
                path.write_text(after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", help="explicit stable server tag, e.g. 0.85.1")
    parser.add_argument("--dashboard", help="explicit stable dashboard tag, e.g. v2.102.1")
    parser.add_argument("--write", action="store_true", help="apply the displayed changes")
    args = parser.parse_args()
    try:
        update(ROOT, resolve("netbird-server", args.server),
               resolve("dashboard", args.dashboard), args.write)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"NetBird update failed: {error}\n")


if __name__ == "__main__":
    main()
