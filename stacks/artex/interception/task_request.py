"""Emit a manual ARTEX task request. This module never contacts ARTEX."""

import argparse
import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit


def origin(value):
    """Accept exact HTTPS origins, rejecting broad or ambiguous target inputs."""
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment
            or parsed.path not in ("", "/") or "*" in value
            or any(c.isspace() for c in value)):
        raise ValueError("Select exact HTTPS origins without paths or credentials")
    host = parsed.hostname.lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not all(part and all(c.isascii() and (c.isalnum() or c == "-")
                                for c in part) for part in host.split(".")):
            raise ValueError("Invalid target hostname") from None
    else:
        if address.is_link_local or address.is_unspecified or address.is_multicast:
            raise ValueError("Link-local, unspecified and multicast targets are blocked")
    port = 443 if parsed.port is None else parsed.port
    if not 1 <= port <= 65535:
        raise ValueError("Invalid target port")
    authority = f"[{host}]" if ":" in host else host
    return f"https://{authority}" + (f":{port}" if port != 443 else ""), host


def build_request(template, selected, inventory):
    policy = json.loads(Path(__file__).with_name("policy.json").read_text())
    targets = sorted({origin(value)[0] for value in selected})
    if not targets:
        raise ValueError("Select at least one exact HTTPS origin")
    selected_hosts = {origin(value)[1] for value in targets}
    configured = {origin(value)[1] for value in inventory}
    if not selected_hosts <= configured:
        raise ValueError("Selected hosts must exist in the supplied inventory")
    rules = list(template.get("intercept_rules") or [])
    for rule in policy["template_rules"]:
        if rule not in rules:
            rules.append(dict(rule))
    for host in sorted(configured - selected_hosts):
        rules.append(dict(enabled=True, action="block", kind="exact_domain",
                          pattern=host, note="Unselected configured host"))
    goal = template["goal"]
    if policy["goal_marker"] not in goal:
        goal += "\n\n" + policy["goal_append"]
    goal += "\n\nSelected origins for this task only:\n" + "\n".join(targets)
    return dict(name=template["name"], description="Manual assessment of " + ", ".join(targets),
                goal=goal, target_gate=True, seed_first_intent=False,
                company_ids=[], timeout_seconds=1800, intercept_rules=rules)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True,
                        help="One exported native template object")
    parser.add_argument("--inventory", type=Path, required=True,
                        help="JSON array of configured HTTPS origins")
    parser.add_argument("--target", action="append", required=True)
    args = parser.parse_args()
    try:
        request = build_request(json.loads(args.template.read_text()), args.target,
                                json.loads(args.inventory.read_text()))
    except (ValueError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(request, indent=2))


if __name__ == "__main__":
    main()
