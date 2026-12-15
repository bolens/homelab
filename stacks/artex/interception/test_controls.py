import copy
import unittest

from configure import load_policy, reconcile
from task_request import build_request, origin


class TaskRequestTests(unittest.TestCase):
    def setUp(self):
        self.template = dict(name="Homelab example", goal="Inspect the selected service.",
                             intercept_rules=[])
        self.inventory = ["https://app.example.com", "https://secrets.example.com"]

    def test_requires_explicit_target_and_inventory_membership(self):
        for targets in ([], ["https://other.example.com"]):
            with self.assertRaises(ValueError):
                build_request(self.template, targets, self.inventory)

    def test_exact_origin_validation(self):
        invalid = ["http://app.example.com", "https://*.example.com", "https://app.example.com/x",
                   "https://user:password@app.example.com", "https://169.254.169.254",
                   "https://[fe80::1]", "https://app.example.com:0", "https://a.example.com?q=x"]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                origin(value)
        self.assertEqual(origin("https://APP.example.com:443/"),
                         ("https://app.example.com", "app.example.com"))

    def test_gated_request_blocks_neighbors_preserves_rules_and_never_links_company(self):
        original = dict(enabled=True, action="block", kind="exact_domain", pattern="keep.example.com")
        self.template["intercept_rules"].append(original)
        request = build_request(self.template, [self.inventory[0]], self.inventory)
        self.assertTrue(request["target_gate"])
        self.assertFalse(request["seed_first_intent"])
        self.assertEqual(request["company_ids"], [])
        self.assertIn(original, request["intercept_rules"])
        blocks = {r["pattern"] for r in request["intercept_rules"]}
        self.assertIn("secrets.example.com", blocks)
        self.assertNotIn("app.example.com", blocks)
        self.assertIn("169.254.0.0/16", blocks)
        self.assertEqual(self.template["goal"], "Inspect the selected service.")


class ReconcileTests(unittest.TestCase):
    def fixture(self):
        policy = load_policy()
        state = {"/api/tasks": {"active": "", "tasks": []},
                 "/api/intercept/rules": {"rules": [dict(id=i, name=f"[built-in] {i}", enabled=True,
                                                        action="deny", priority=100) for i in range(20)]},
                 "/api/tools": {"tools": [dict(key="spawn_task", kind="builtin", enabled=False,
                                               agents=["auto"], description="Preserve this", schema={"type": "object"})]},
                 "/api/intercept/tool-config": {"enabled_tools": ["Bash", "operator_existing_tool"]},
                 "/api/intercept/judge": {"enabled": False},
                 "/api/task-templates": {"templates": [dict(id=1, name="Homelab example", goal="Original goal",
                                                            intercept_rules=[])]}}

        def api(method, path, body=None):
            if method == "GET":
                return copy.deepcopy(state[path])
            if path == "/api/intercept/rules":
                state[path]["rules"].append(dict(body, id=100 + len(state[path]["rules"])))
            elif path.startswith("/api/intercept/rules/") and path.endswith("/toggle"):
                rule_id = int(path.split("/")[-2])
                next(rule for rule in state["/api/intercept/rules"]["rules"]
                     if rule["id"] == rule_id)["enabled"] = body["enabled"]
            elif path.startswith("/api/task-templates/"):
                state["/api/task-templates"]["templates"][0].update(copy.deepcopy(body))
            elif path == "/api/tools/spawn_task":
                state["/api/tools"]["tools"][0].update(copy.deepcopy(body))
            else:
                state[path] = copy.deepcopy(body)
            return {}

        return policy, state, api

    def test_idempotent_preserves_builtins_original_template_and_tool_definition(self):
        policy, state, api = self.fixture()
        builtins = copy.deepcopy(state["/api/intercept/rules"]["rules"])
        self.assertGreater(reconcile(api, policy)["changes"], 0)
        self.assertEqual(reconcile(api, policy)["changes"], 0)
        self.assertEqual(state["/api/intercept/rules"]["rules"][:20], builtins)
        self.assertIn("operator_existing_tool", state["/api/intercept/tool-config"]["enabled_tools"])
        self.assertTrue(state["/api/tools"]["tools"][0]["enabled"])
        self.assertEqual(state["/api/tools"]["tools"][0]["description"], "Preserve this")
        self.assertTrue(state["/api/task-templates"]["templates"][0]["goal"].startswith("Original goal"))

    def test_existing_task_or_custom_tool_refuses_before_mutations(self):
        for path, change in [("/api/tasks", {"active": "1", "tasks": []}),
                             ("/api/tools", {"tools": [dict(kind="shell", key="new_tool")]})]:
            policy, state, api = self.fixture()
            state[path] = change
            before = copy.deepcopy(state)
            with self.assertRaises(ValueError):
                reconcile(api, policy)
            self.assertEqual(state, before)

    def test_enables_disabled_builtin_without_changing_pattern_or_priority(self):
        policy, state, api = self.fixture()
        rule = state["/api/intercept/rules"]["rules"][0]
        rule.update(enabled=False, pattern="original pattern")
        reconcile(api, policy)
        self.assertTrue(rule["enabled"])
        self.assertEqual(rule["pattern"], "original pattern")
        self.assertEqual(rule["priority"], 100)


if __name__ == "__main__":
    unittest.main()
