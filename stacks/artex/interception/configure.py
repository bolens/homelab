"""Reconcile owned ARTEX controls through an authenticated native API adapter."""

import json
from pathlib import Path


def reconcile(api, policy):
    """Caller supplies api(method, path, body=None) after verified recovery checks."""
    tasks = api("GET", "/api/tasks")
    if tasks.get("active") or tasks.get("tasks"):
        raise ValueError("Review existing task state before changing interception controls")
    existing = api("GET", "/api/intercept/rules")["rules"]
    builtins = [rule for rule in existing if rule["name"].startswith("[built-in]")]
    if len(builtins) < 20 or any(rule["action"] != "deny"
                                 or rule["priority"] <= 75 for rule in builtins):
        raise ValueError("Built-in denial protection needs review")
    tools = api("GET", "/api/tools")["tools"]
    if any(tool["kind"] != "builtin" and tool["key"] not in policy.get("reviewed_custom_tools", []) for tool in tools):
        raise ValueError("Review direct custom tools and add explicit approval rules before use")
    changes = 0
    for rule in builtins:
        if not rule["enabled"]:
            api("POST", f"/api/intercept/rules/{rule['id']}/toggle", {"enabled": True})
            changes += 1
    for desired in policy["rules"]:
        matches = [rule for rule in existing if rule["name"] == desired["name"]]
        if len(matches) > 1:
            raise ValueError("Duplicate managed rule names need review")
        if not matches:
            api("POST", "/api/intercept/rules", desired)
            changes += 1
        elif any(matches[0].get(key) != value for key, value in desired.items()):
            api("PUT", f"/api/intercept/rules/{matches[0]['id']}", desired)
            changes += 1
    tool_config = api("GET", "/api/intercept/tool-config")
    enabled = sorted(set(tool_config["enabled_tools"]) | set(policy["enabled_tools"]) |
                     {tool["key"] for tool in tools if tool["kind"] != "builtin"})
    if enabled != sorted(tool_config["enabled_tools"]):
        api("PUT", "/api/intercept/tool-config", {"enabled_tools": enabled})
        changes += 1
    for tool in tools:
        if tool["key"] in policy["tool_states"] and tool["enabled"] != policy["tool_states"][tool["key"]]:
            body = {key: tool[key] for key in ["description", "schema", "agents"]}
            body["enabled"] = policy["tool_states"][tool["key"]]
            api("PUT", "/api/tools/" + tool["key"], body)
            changes += 1
    judge = api("GET", "/api/intercept/judge")
    if judge["enabled"]:
        judge["enabled"] = False
        api("PUT", "/api/intercept/judge", judge)
        changes += 1
    templates = api("GET", "/api/task-templates")["templates"]
    owned = [template for template in templates if template["name"].startswith("Homelab ")]
    for template in owned:
        patch = {}
        goal = template["goal"]
        for old, new in policy.get("goal_replacements", {}).items():
            goal = goal.replace(old, new)
        if policy["goal_marker"] not in goal:
            goal += "\n\n" + policy["goal_append"]
        if goal != template["goal"]:
            patch["goal"] = goal
        rules = list(template.get("intercept_rules") or [])
        before = len(rules)
        for desired in policy["template_rules"]:
            if not any(all(rule.get(key) == desired[key]
                           for key in ["enabled", "action", "kind", "pattern"])
                       for rule in rules):
                rules.append(desired)
        if len(rules) != before:
            patch["intercept_rules"] = rules
        if patch:
            api("PATCH", f"/api/task-templates/{template['id']}", patch)
            changes += 1
    return dict(changes=changes, managed_rules=len(policy["rules"]),
                templates=len(owned), enabled_tool_names=len(enabled),
                target_gate="Required at manual task creation", judge_enabled=False)


def load_policy():
    return json.loads(Path(__file__).with_name("policy.json").read_text())
