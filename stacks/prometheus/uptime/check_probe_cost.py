#!/usr/bin/env python3
"""Refuse uptime probes that download whole pages over the public path.

The blackbox-uptime exporter uses public DNS, so every public probe leaves
through the home connection and comes back through Cloudflare. At one probe a
minute, a 345 KB page costs about 500 MB of upload a day. A public target must
therefore use a light module: HEAD, or a body_size_limit of at most 16 KB.
Container names and private addresses stay at home and are not limited.

    python3 check_probe_cost.py
    python3 check_probe_cost.py --blackbox blackbox.yml --targets targets.yml \\
        --scrape prometheus.yml
"""

import argparse
import ipaddress
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import yaml

HERE = Path(__file__).resolve().parent
BLACKBOX = HERE.parents[1] / "blackbox-exporter" / "blackbox.yml.example"
TARGETS = HERE / "uptime-http-targets.yml.example"
SCRAPES = [HERE / "uptime-scrape.yml.example", HERE.parent / "prometheus.yml.example"]
EXPORTER = "blackbox-uptime"
MAX_BODY = 16 * 1024
UNITS = {"": 1, "B": 1, "KB": 1024, "KIB": 1024, "MB": 1024**2, "MIB": 1024**2}  # Blackbox counts KB as 1024
HINT = ("use a small health address with uptime_http_health_2xx, or "
        "uptime_http_head_2xx if the app answers HEAD")


def body_limit(value):
    """Bytes for a Blackbox size such as 16KB; None when absent, 0 or unknown."""
    match = re.fullmatch(r"([0-9.]+)\s*([A-Za-z]*)", str(value or "").strip())
    if not match or match[2].upper() not in UNITS:
        return None
    return float(match[1]) * UNITS[match[2].upper()] or None


def is_light(module):
    if module.get("prober") != "http":
        return True
    http = module.get("http") or {}
    limit = body_limit(http.get("body_size_limit"))
    return http.get("method", "GET").upper() == "HEAD" or (limit is not None and limit <= MAX_BODY)


def is_public(target):
    """Container names and private addresses stay at home; other names do not."""
    host = urlsplit(target if "://" in target else f"//{target}").hostname or ""
    try:
        return not ipaddress.ip_address(host).is_private
    except ValueError:
        return "." in host


def scrape_jobs(document):
    return document.get("scrape_configs") or [] if isinstance(document, dict) else document or []


def static_groups(job):
    """Static target groups of a job that probes through the uptime exporter."""
    rules = job.get("relabel_configs") or []
    if any(str(r.get("replacement", "")).split(":")[0] == EXPORTER for r in rules):
        module = ((job.get("params") or {}).get("module") or ["http_2xx"])[0]
        for group in job.get("static_configs") or []:
            yield {"targets": group.get("targets") or [],
                   "labels": {"__param_module": module, **(group.get("labels") or {})}}


def problems(modules, groups):
    found = []
    for group in groups:
        labels = group.get("labels") or {}
        name = labels.get("__param_module", "http_2xx")
        for target in filter(is_public, group["targets"]):
            if name not in modules:
                found.append(f"{target}: unknown module {name}")
            elif not is_light(modules[name]):
                found.append(f"{target}: {name} downloads the whole page; {HINT}")
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blackbox", type=Path, default=BLACKBOX)
    ap.add_argument("--targets", type=Path, default=TARGETS)
    ap.add_argument("--scrape", type=Path, nargs="*", default=SCRAPES)
    args = ap.parse_args(argv)
    modules = yaml.safe_load(args.blackbox.read_text())["modules"]
    groups = list(yaml.safe_load(args.targets.read_text()))
    for path in args.scrape:
        for job in scrape_jobs(yaml.safe_load(path.read_text())):
            groups.extend(static_groups(job))
    found = problems(modules, groups)
    for problem in found:
        print(problem, file=sys.stderr)
    if not found:
        print(f"probe cost: {sum(len(g['targets']) for g in groups)} uptime targets are light or internal")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
