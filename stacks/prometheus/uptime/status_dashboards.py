#!/usr/bin/env python3
"""Render the public status pages in status-pages.json as Grafana dashboards.

One dashboard per page, uid ``status-<slug>``. Each display group gets a
24-hour state timeline and a 24-hour availability bar, both selecting the
uptime probes by their ``uptime_name`` label and aggregating every other
label away, so the shared dashboards publish names and states but no URLs,
hosts or container details.

    python3 status_dashboards.py            # write the dashboards
    python3 status_dashboards.py --check    # fail if they are stale
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_PAGES = HERE / "status-pages.json"
DEFAULT_OUT = HERE.parents[1] / "grafana" / "provisioning_dashboards.example" / "json"
DATASOURCE = {"type": "prometheus", "uid": "prometheus"}
JOBS = 'job=~"uptime_http|uptime_tcp"'
RE2_SPECIAL = set("\\.+*?()|[]{}^$")


def name_regex(names):
    """Anchored alternation of literal names, escaped for a PromQL string."""
    escaped = ("".join("\\\\" + c if c in RE2_SPECIAL else c for c in n) for n in names)
    return "|".join(escaped).replace('"', '\\"')


def timeline(panel_id, title, selector, height, y):
    return {
        "id": panel_id, "type": "state-timeline", "title": title,
        "datasource": DATASOURCE,
        "gridPos": {"h": height, "w": 16, "x": 0, "y": y},
        "targets": [{"refId": "A", "datasource": DATASOURCE, "range": True,
                     "expr": f"max by (uptime_name) (probe_success{{{selector}}})",
                     "legendFormat": "{{uptime_name}}"}],
        "fieldConfig": {
            "defaults": {
                "mappings": [{"type": "value", "options": {
                    "0": {"text": "Down", "color": "red", "index": 0},
                    "1": {"text": "Up", "color": "green", "index": 1}}}],
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": [
                    {"color": "red", "value": None}, {"color": "green", "value": 1}]},
                "custom": {"fillOpacity": 80, "lineWidth": 0},
            },
            "overrides": [],
        },
        "options": {"showValue": "never", "mergeValues": True, "rowHeight": 0.8,
                    "alignValue": "left", "legend": {"showLegend": False},
                    "tooltip": {"mode": "single", "sort": "none"}},
    }


def availability(panel_id, selector, height, y):
    return {
        "id": panel_id, "type": "bargauge", "title": "Availability (24h)",
        "datasource": DATASOURCE,
        "gridPos": {"h": height, "w": 8, "x": 16, "y": y},
        "targets": [{"refId": "A", "datasource": DATASOURCE, "instant": True, "range": False,
                     "expr": f"100 * avg by (uptime_name) (avg_over_time(probe_success{{{selector}}}[24h]))",
                     "legendFormat": "{{uptime_name}}"}],
        "fieldConfig": {
            "defaults": {
                "unit": "percent", "decimals": 2, "min": 90, "max": 100,
                "color": {"mode": "thresholds"},
                "thresholds": {"mode": "absolute", "steps": [
                    {"color": "red", "value": None}, {"color": "orange", "value": 99},
                    {"color": "green", "value": 99.9}]},
            },
            "overrides": [],
        },
        "options": {"orientation": "horizontal", "displayMode": "basic", "showUnfilled": True,
                    "valueMode": "color", "namePlacement": "left", "sizing": "auto",
                    "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}},
    }


def dashboard(page):
    panels = [{
        "id": 1, "type": "text", "title": "",
        "gridPos": {"h": 3, "w": 24, "x": 0, "y": 0},
        "options": {"mode": "markdown", "content":
                    f"{page['description']}\n\nEach service is checked every minute from the "
                    "homelab. No private hostnames, containers or databases are published here."},
    }]
    y, next_id = 3, 2
    for group in page["groups"]:
        names = group["monitors"]
        selector = f'{JOBS},uptime_name=~"{name_regex(names)}"'
        height = max(4, 2 + len(names))
        panels.append(timeline(next_id, group["name"], selector, height, y))
        panels.append(availability(next_id + 1, selector, height, y))
        y, next_id = y + height, next_id + 2
    return {
        "uid": f"status-{page['slug']}", "title": page["title"],
        "description": page["description"], "tags": ["status", "uptime"],
        "editable": False, "graphTooltip": 0, "refresh": "1m",
        "time": {"from": "now-24h", "to": "now"},
        "timepicker": {"hidden": True}, "timezone": "browser",
        "schemaVersion": 41, "version": 1, "links": [],
        "annotations": {"list": []}, "templating": {"list": []},
        "panels": panels,
    }


def render(pages):
    return {f"status-{p['slug']}.json": json.dumps(dashboard(p), indent=2) + "\n"
            for p in pages["pages"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, default=DEFAULT_PAGES)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--check", action="store_true", help="fail if the dashboards are stale")
    args = ap.parse_args(argv)
    files = render(json.loads(args.pages.read_text()))
    stale = [n for n, text in files.items()
             if not (args.out / n).exists() or (args.out / n).read_text() != text]
    if args.check:
        if stale:
            print(f"stale status dashboards: {', '.join(stale)}; run status_dashboards.py", file=sys.stderr)
            return 1
        return 0
    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (args.out / name).write_text(text)
    print(f"wrote {len(files)} dashboards to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
