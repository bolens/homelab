#!/usr/bin/env python3
"""Convert a read-only Uptime Kuma export into tracked Prometheus uptime inputs.

Input is the TSV produced by kuma-export.sql. Outputs are deterministic:

* uptime-http-targets.yml.example and uptime-tcp-targets.yml.example
  (Prometheus file_sd groups; the private domain is replaced by example.com),
* containers-<host>.list.example for the node-exporter container-health writer,
* PARITY.md mapping every Kuma monitor to its replacement.

Each target gets its own group carrying uptime_name (the Kuma monitor name),
which the status dashboards in status-pages.json select by.

The export holds no tokens; query strings are refused rather than copied.
Uptime Kuma is retired: this ran once against the last export. Maintain the
target files by hand now, keeping the same labels.
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

PLACEHOLDER_DOMAIN = "example.com"
GROVE_HOST = "grove-host"
BAMBOO_HOST = "bamboo-host"

# Monitors whose service no longer exists; they are listed, not migrated.
RETIRED = {
    "Headscale": "Headscale was retired for NetBird (#804)",
    "Uptime Kuma": "Uptime Kuma itself is being retired",
    "MinIO": "MinIO was replaced by RustFS (#813)",
    "Seafile": "Seafile no longer runs on grove",
    "grove-host: seafile": "Seafile no longer runs on grove",
    "grove-host: seafile-mariadb": "Seafile no longer runs on grove",
    "grove-host: seafile-memcached": "Seafile no longer runs on grove",
    "grove-host: cloudflare-mesh": "The Cloudflare mesh was retired for NetBird (#804)",
    "grove-host: woodpecker-ci02": "This Woodpecker agent no longer runs on grove",
}

JSON_MODULES = {
    ("status", "up"): "uptime_json_status_up",
    ("database", "ok"): "uptime_json_database_ok",
    ("res", "pong"): "uptime_json_res_pong",
}


def http_module(row):
    codes = tuple(json.loads(row["status_codes"] or '["200-299"]'))
    follow = row["max_redirects"] not in ("", "0")
    if row["type"] == "json-query":
        key = (row["json_path"], row["expected_value"])
        if key not in JSON_MODULES:
            raise ValueError(f"{row['name']}: unsupported JSON query {key}")
        return JSON_MODULES[key]
    table = {
        (("200-299",), True): "http_2xx",
        (("200-299",), False): "uptime_http_2xx_noredirect",
        (("302",), False): "uptime_http_302_noredirect",
        (("200-299", "302", "303"), False): "uptime_http_2xx_302_303_noredirect",
        (("200-299", "300-399", "401"), True): "uptime_http_2xx_3xx_401",
    }
    try:
        return table[(codes, follow)]
    except KeyError:
        raise ValueError(f"{row['name']}: unsupported status/redirect rule {codes} follow={follow}") from None


def scrub_url(url, domain):
    if "?" in url:
        raise ValueError("query strings are not migrated; review the monitor by hand")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if domain and (host == domain or host.endswith("." + domain)):
        url = url.replace(domain, PLACEHOLDER_DOMAIN, 1)
    elif "." in host:
        raise ValueError(f"URL host {host!r} is outside --domain; refusing to publish it")
    return url


def host_of(row, grove_maintenance):
    titles = [t for t in row["maintenance"].split(";") if t]
    return GROVE_HOST if grove_maintenance in titles else BAMBOO_HOST


def status_names(pages):
    """Return every monitor name listed in status-pages.json."""
    return {name for page in pages.get("pages", []) for group in page["groups"]
            for name in group["monitors"]}


def convert(rows, domain, grove_maintenance):
    http = defaultdict(list)
    tcp = defaultdict(list)
    containers = defaultdict(set)
    parity = []
    for row in rows:
        name, kind, group = row["name"], row["type"], row["grp"]
        host = host_of(row, grove_maintenance)
        if row["active"] != "1":
            parity.append((group, name, kind, "not migrated", "inactive in Kuma"))
            continue
        if name in RETIRED:
            parity.append((group, name, kind, "not migrated", RETIRED[name]))
            continue
        interval = int(row["interval"])
        if kind in ("http", "json-query"):
            module = http_module(row)
            url = scrub_url(row["url"], domain)
            labels = (group, host, module, interval)
            http[labels].append((url, name))
            parity.append((group, name, kind, f"`uptime_http` {module}", "UptimeProbeFailed"))
        elif kind == "port":
            target = f"{row['host']}:{row['port']}"
            tcp[(group, host, "tcp_connect", interval)].append((target, name))
            parity.append((group, name, kind, "`uptime_tcp` tcp_connect", "UptimeProbeFailed"))
        elif kind == "docker":
            container = row["docker_container"]
            containers[BAMBOO_HOST].add(container)
            parity.append((group, name, kind, f"container-health `{container}`",
                           "UptimeContainerDown"))
        elif kind == "push":
            label = name.split(": ", 1)[-1]
            if name == "Restic Backup":
                parity.append((group, name, kind, "`restic_backup_*` textfile", "ResticBackupFailed, ResticBackupStale"))
            elif label == "Recyclarr preview":
                parity.append((group, name, kind, "`recyclarr_preview_*` textfile",
                               "RecyclarrPreviewFailed, RecyclarrPreviewStale"))
            elif name.startswith("grove-host: "):
                containers[GROVE_HOST].add(label)
                extra = ", NzbgetFailureDigestUndelivered" if label == "nzbget" else ""
                parity.append((group, name, kind, f"container-health `{label}`",
                               f"UptimeContainerDown{extra}"))
            else:
                raise ValueError(f"{name}: unknown push caller")
        else:
            raise ValueError(f"{name}: unsupported monitor type {kind}")
    return http, tcp, containers, parity


def file_sd(groups):
    out = ["# Generated once from the last Uptime Kuma export by kuma_to_prometheus.py.",
           "# Kuma is retired: edit by hand now, one group per target with the same labels.",
           "# example.com is replaced with the real domain by the scrape job's relabel rule.",
           "# status-pages.json refers to targets by uptime_name."]
    entries = sorted((name, target, key) for key, items in groups.items() for target, name in items)
    for name, target, (group, host, module, interval) in entries:
        out.append("- labels:")
        out.append(f"    uptime_name: {json.dumps(name)}")
        out.append(f"    uptime_group: {json.dumps(group)}")
        out.append(f"    host: {host}")
        out.append(f"    __param_module: {module}")
        out.append(f"    __scrape_interval__: {interval}s")
        out.append("  targets:")
        out.append(f"  - {json.dumps(target)}")
    return "\n".join(out) + "\n"


def parity_md(parity):
    out = ["# Uptime Kuma parity", "",
           "Generated by `kuma_to_prometheus.py` from a read-only Kuma export.",
           "URLs are omitted; see the target files for scrubbed probe targets.", "",
           "| Kuma group | Kuma monitor | Kuma type | Replacement | Alert |",
           "|---|---|---|---|---|"]
    for group, name, kind, repl, alert in sorted(parity):
        cell = lambda s: (s or "(none)").replace("|", "\\|")
        out.append(f"| {cell(group)} | {cell(name)} | {kind} | {repl} | {alert} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("export", type=Path, help="TSV from kuma-export.sql")
    ap.add_argument("--domain", required=True, help="private domain to replace with example.com")
    ap.add_argument("--grove-maintenance", default="Grove daily backup pause",
                    help="Kuma maintenance title that marks grove-hosted monitors")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--status-pages", type=Path,
                    default=Path(__file__).resolve().parent / "status-pages.json")
    ap.add_argument("--containers-out", type=Path,
                    default=Path(__file__).resolve().parents[2] / "node-exporter" / "container-health")
    args = ap.parse_args(argv)
    with args.export.open(newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    try:
        http, tcp, containers, parity = convert(rows, args.domain, args.grove_maintenance)
        status = status_names(json.loads(args.status_pages.read_text())) if args.status_pages.exists() else set()
        probed = {name for items in (*http.values(), *tcp.values()) for _, name in items}
        missing = sorted(status - probed)
        if missing:
            raise ValueError(f"status-pages.json lists monitors with no probe: {missing}")
    except ValueError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    (args.out / "uptime-http-targets.yml.example").write_text(file_sd(http))
    (args.out / "uptime-tcp-targets.yml.example").write_text(file_sd(tcp))
    (args.out / "PARITY.md").write_text(parity_md(parity))
    args.containers_out.mkdir(parents=True, exist_ok=True)
    for host, names in containers.items():
        short = host.removesuffix("-host")
        (args.containers_out / f"containers-{short}.list.example").write_text(
            "# Generated by stacks/prometheus/uptime/kuma_to_prometheus.py.\n"
            "# One expected container name per line.\n" + "\n".join(sorted(names)) + "\n")
    print(f"{sum(map(len, http.values()))} http, {sum(map(len, tcp.values()))} tcp, "
          + ", ".join(f"{len(v)} {k} containers" for k, v in sorted(containers.items()))
          + f", {len(parity)} parity rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
