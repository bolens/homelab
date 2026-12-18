#!/usr/bin/env python3
"""List Compose projects whose recorded input files no longer exist.

Read-only. Docker Compose records the files a project was created from in
container labels (`com.docker.compose.project.config_files` and
`com.docker.compose.project.environment_file`). If a later cleanup removes
those files, the containers keep running but nobody can recreate them as
recorded. This check reads those labels and tests whether each path exists.

Paths recorded by a containerized deployer such as Arcane are container paths.
Map them to host paths with `--map CONTAINER_PREFIX=HOST_PREFIX`. By default
the script maps `/app/data/` through the host source of the running Arcane
manager's `/app/data` mount.

A project adopted without recreation keeps labels that name its old files. It
is reported as `owned` rather than missing when an owner directory holds
`<project>/compose.yaml`: Arcane's projects directory (found through the same
mount) and any `--owner-root`. With `--verify-hash` the script also renders
that owner file with `docker compose config --hash` and requires every
container's `com.docker.compose.config-hash` to match, so a later recreate
through the owner is a no-op.

Bind-mount sources are checked too: a running container keeps its old mount,
but the next recreate would make Docker create an empty directory in place of a
deleted file. A missing source under a mount point listed in `/etc/fstab` that
is not currently mounted is reported as `unmounted` instead of `missing`: the
remote share is down, the files may be fine, and nobody should create the path.
An owner directory does not cover missing bind sources, because the owner file
names the same paths. Use `--skip-binds` to check only Compose inputs.

Inputs that still exist but live in a dated operation folder (a path component
ending in `-YYYYMMDD`) are listed as warnings: the next cleanup of that folder
breaks the recreate. They do not change the exit status unless `--strict` is
given. Labels of a project that has an owner directory are not warned about,
because the owner file replaces them; bind sources always are.

Run it with permission to read private project folders (root on a host whose
Arcane projects are 0700). Unreadable paths are reported separately from
missing ones. Only `--verify-hash` reads file contents, through Compose, and
it prints hashes, never values.

Exit status: 0 when every project has its recorded inputs or a verified owner,
1 otherwise, 2 on usage or Docker errors.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field

PROJECT_LABEL = "com.docker.compose.project"
CONFIG_LABEL = "com.docker.compose.project.config_files"
ENV_LABEL = "com.docker.compose.project.environment_file"
HASH_LABEL = "com.docker.compose.config-hash"
SERVICE_LABEL = "com.docker.compose.service"
AUTO_MAP_DESTINATION = "/app/data"
AUTO_MAP_IMAGE = "arcane"  # matches ghcr.io/getarcaneapp/manager and arcane images


DATED_FOLDER = re.compile(r"/[^/]*-20\d{6}(?:[-/][^/]*)?/")

OWNER_FILES = ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")


@dataclass
class Project:
    name: str
    states: set[str] = field(default_factory=set)
    inputs: dict[str, str] = field(default_factory=dict)  # recorded path -> kind
    hashes: dict[str, str] = field(default_factory=dict)  # container name -> config hash
    binds: dict[str, str] = field(default_factory=dict)  # host source -> container destination


def run_docker(docker: list[str], args: list[str]) -> str:
    result = subprocess.run([*docker, *args], check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"docker {args[0]} failed")
    return result.stdout


def inspect_containers(docker: list[str], include_stopped: bool) -> list[dict]:
    ps = ["ps", "--quiet", "--no-trunc"]
    if include_stopped:
        ps.append("--all")
    ids = run_docker(docker, ps).split()
    if not ids:
        return []
    return json.loads(run_docker(docker, ["inspect", *ids]))


def auto_maps(containers: list[dict]) -> list[tuple[str, str]]:
    maps: list[tuple[str, str]] = []
    for container in containers:
        if not (container.get("State") or {}).get("Running"):
            continue
        image = (container.get("Config") or {}).get("Image", "")
        repository = image.split("@", 1)[0].rsplit(":", 1)[0] if ":" in image.rsplit("/", 1)[-1] else image.split("@", 1)[0]
        if AUTO_MAP_IMAGE not in repository:
            continue
        for mount in container.get("Mounts") or []:
            if mount.get("Destination") == AUTO_MAP_DESTINATION and mount.get("Source"):
                pair = (AUTO_MAP_DESTINATION + "/", mount["Source"].rstrip("/") + "/")
                if pair not in maps:
                    maps.append(pair)
    return maps


def collect(containers: list[dict]) -> dict[str, Project]:
    projects: dict[str, Project] = {}
    for container in containers:
        labels = (container.get("Config") or {}).get("Labels") or {}
        name = labels.get(PROJECT_LABEL)
        if not name:
            continue
        project = projects.setdefault(name, Project(name))
        project.states.add((container.get("State") or {}).get("Status", "unknown"))
        if labels.get(HASH_LABEL):
            name_ = (container.get("Name") or container.get("Id", "")).lstrip("/")
            project.hashes[name_] = f"{labels.get(SERVICE_LABEL, '')}={labels[HASH_LABEL]}"
        for label, kind in ((CONFIG_LABEL, "config"), (ENV_LABEL, "env")):
            for path in filter(None, (labels.get(label) or "").split(",")):
                project.inputs.setdefault(path, kind)
        for mount in container.get("Mounts") or []:
            if mount.get("Type") == "bind" and mount.get("Source"):
                project.binds.setdefault(mount["Source"], mount.get("Destination", ""))
    return projects


def unescape_mount(field_: str) -> str:
    return field_.replace("\\040", " ").replace("\\011", "\t").replace("\\012", "\n").replace("\\134", "\\")


def read_mounted(mountinfo: str) -> set[str]:
    try:
        with open(mountinfo, encoding="utf-8") as handle:
            return {unescape_mount(line.split()[4]) for line in handle if len(line.split()) > 4}
    except OSError:
        return set()


def read_fstab(fstab: str) -> set[str]:
    points: set[str] = set()
    try:
        with open(fstab, encoding="utf-8") as handle:
            for line in handle:
                fields = line.split()
                if len(fields) >= 2 and not fields[0].startswith("#") and fields[1].startswith("/"):
                    points.add(unescape_mount(fields[1]).rstrip("/") or "/")
    except OSError:
        pass
    return points


def bind_status(path: str, expected: set[str], mounted: set[str]) -> str:
    status = path_status(path)
    if status != "missing":
        return status
    under = [point for point in expected if point != "/" and (path == point or path.startswith(point + "/"))]
    if under and max(under, key=len) not in mounted:
        return "unmounted"
    return "missing"


def host_path(path: str, maps: list[tuple[str, str]]) -> str:
    for prefix, target in maps:
        if path.startswith(prefix):
            return target + path[len(prefix):]
    return path


def path_status(path: str) -> str:
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return "missing"
    except PermissionError:
        return "unreadable"
    return "ok"


def find_owner(project: str, roots: list[str]) -> str | None:
    for root in roots:
        for name in OWNER_FILES:
            candidate = os.path.join(root, project, name)
            if path_status(candidate) == "ok":
                return candidate
    return None


def verify_owner(docker: list[str], project: Project, owner: str) -> str:
    directory = os.path.dirname(owner)
    result = subprocess.run(
        [*docker, "compose", "-p", project.name, "--project-directory", directory,
         "-f", owner, "config", "--hash", "*"],
        check=False, capture_output=True, text=True, cwd=directory,
    )
    if result.returncode != 0:
        return "unrenderable"
    rendered = dict(line.split(None, 1) for line in result.stdout.splitlines() if line.strip())
    for recorded in project.hashes.values():
        service, _, value = recorded.partition("=")
        if rendered.get(service, "").strip() != value:
            return "drift"
    return "ok"


def parse_map(value: str) -> tuple[str, str]:
    prefix, sep, target = value.partition("=")
    if not sep or not prefix or not target:
        raise argparse.ArgumentTypeError("expected CONTAINER_PREFIX=HOST_PREFIX")
    return prefix.rstrip("/") + "/", target.rstrip("/") + "/"


def build_report(
    projects: dict[str, Project],
    maps: list[tuple[str, str]],
    ignore: set[str],
    owner_roots: list[str] | None = None,
    verify=None,
    bind_check=None,
) -> list[dict]:
    report = []
    for name in sorted(projects):
        if name in ignore:
            continue
        project = projects[name]
        entries = [
            {
                "kind": kind,
                "recorded": path,
                "host": host_path(path, maps),
                "status": path_status(host_path(path, maps)),
            }
            for path, kind in sorted(project.inputs.items())
        ]
        if not entries:
            entries = [{"kind": "config", "recorded": "", "host": "", "status": "unrecorded"}]
        recorded_ok = all(e["status"] == "ok" for e in entries)
        item = {
            "project": name,
            "states": sorted(project.states),
            "ok": recorded_ok,
            "inputs": entries,
        }
        if not recorded_ok:
            owner = find_owner(name, owner_roots or [])
            if owner:
                item["owner"] = owner
                item["owner_hash"] = verify(project, owner) if verify else "unchecked"
                item["ok"] = item["owner_hash"] in ("ok", "unchecked")
        has_owner = "owner" in item or find_owner(name, owner_roots or []) is not None
        dated = [] if has_owner else [
            {"kind": e["kind"], "path": e["host"]} for e in entries
            if e["status"] == "ok" and DATED_FOLDER.search(e["host"])
        ]
        dated += [
            {"kind": "bind", "path": source} for source in sorted(project.binds)
            if DATED_FOLDER.search(source) and path_status(source) == "ok"
        ] if bind_check else []
        if dated:
            item["dated"] = dated
        if bind_check:
            binds = [
                {"source": source, "target": target, "status": bind_check(source)}
                for source, target in sorted(project.binds.items())
            ]
            bad = [b for b in binds if b["status"] != "ok"]
            if bad:
                item["binds"] = bad
                item["ok"] = False
        report.append(item)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--docker",
        default=os.environ.get("DOCKER", "docker"),
        help="Docker command, split on spaces (default: $DOCKER or docker)",
    )
    parser.add_argument(
        "--all", action="store_true", help="include stopped and created containers"
    )
    parser.add_argument(
        "--map",
        action="append",
        type=parse_map,
        default=[],
        help="map a recorded path prefix to a host prefix (CONTAINER=HOST); repeatable",
    )
    parser.add_argument(
        "--no-auto-map",
        action="store_true",
        help=f"do not map {AUTO_MAP_DESTINATION}/ through the running Arcane manager's mount",
    )
    parser.add_argument(
        "--owner-root",
        action="append",
        default=[],
        help="directory holding <project>/compose.yaml owners; repeatable",
    )
    parser.add_argument(
        "--verify-hash",
        action="store_true",
        help="require an owner's rendered config hashes to match its containers",
    )
    parser.add_argument("--strict", action="store_true", help="fail on inputs kept in dated operation folders")
    parser.add_argument("--skip-binds", action="store_true", help="do not check bind-mount sources")
    parser.add_argument("--mountinfo", default="/proc/self/mountinfo", help=argparse.SUPPRESS)
    parser.add_argument("--fstab", default="/etc/fstab", help=argparse.SUPPRESS)
    parser.add_argument("--ignore", action="append", default=[], help="project to skip; repeatable")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    parser.add_argument("--verbose", action="store_true", help="also list healthy projects")
    args = parser.parse_args(argv)

    try:
        containers = inspect_containers(args.docker.split(), args.all)
    except (RuntimeError, json.JSONDecodeError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    maps = list(args.map)
    if not args.no_auto_map:
        maps.extend(pair for pair in auto_maps(containers) if pair not in maps)
    owner_roots = list(args.owner_root)
    if not args.no_auto_map:
        owner_roots.extend(
            target + "projects" for prefix, target in maps
            if prefix == AUTO_MAP_DESTINATION + "/" and target + "projects" not in owner_roots
        )
    docker = args.docker.split()
    verify = (lambda project, owner: verify_owner(docker, project, owner)) if args.verify_hash else None
    bind_check = None
    if not args.skip_binds:
        expected, mounted = read_fstab(args.fstab), read_mounted(args.mountinfo)
        bind_check = lambda source: bind_status(source, expected, mounted)  # noqa: E731
    report = build_report(collect(containers), maps, set(args.ignore), owner_roots, verify, bind_check)
    problems = sum(not item["ok"] for item in report)
    warnings = sum(bool(item.get("dated")) for item in report)
    if args.strict:
        problems = sum(not item["ok"] or bool(item.get("dated")) for item in report)

    if args.json:
        json.dump({"maps": maps, "projects": report, "problems": problems, "warnings": warnings}, sys.stdout, indent=2)
        print()
    else:
        for item in report:
            if item["ok"] and not item.get("dated") and not args.verbose:
                continue
            if "owner" in item:
                label = f"owned by {item['owner']} (hash {item['owner_hash']})"
            elif item["ok"]:
                label = "ok"
            else:
                label = "MISSING INPUTS" if any(e["status"] != "ok" for e in item["inputs"]) else "inputs ok"
            if item.get("binds"):
                label += "; MISSING BIND SOURCES"
            if item.get("dated"):
                label += "; inputs in dated operation folders"
            print(f"{item['project']} [{','.join(item['states'])}]: {label}")
            for entry in item["inputs"]:
                if (entry["status"] == "ok" or "owner" in item) and not args.verbose:
                    continue
                shown = entry["recorded"]
                if entry["host"] != entry["recorded"]:
                    shown += f" -> {entry['host']}"
                print(f"  {entry['status']:<10} {entry['kind']:<6} {shown}")
            for bind in item.get("binds", []):
                print(f"  {bind['status']:<10} bind   {bind['source']} -> {bind['target']}")
            for entry in item.get("dated", []):
                print(f"  {'dated':<10} {entry['kind']:<6} {entry['path']}")
        owned = sum("owner" in item and item["ok"] for item in report)
        print(
            f"{problems} of {len(report)} Compose projects cannot be recreated from recorded inputs or an owner"
            f" ({owned} owned with stale labels); {warnings} keep inputs in dated operation folders."
        )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
