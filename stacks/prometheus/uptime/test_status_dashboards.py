import json
import re
import tempfile
import unittest
from pathlib import Path

import status_dashboards as s

PAGES = {"pages": [{"slug": "svc", "title": "Svc", "description": "D",
                    "groups": [{"name": "G", "monitors": ["Cal.com", "A (b)", "Plain"]}]}]}


class StatusDashboardTests(unittest.TestCase):
    def test_regex_matches_only_literal_names(self):
        expr = s.name_regex(["Cal.com", "A (b)", "Plain"])
        pattern = expr.replace("\\\\", "\\")  # undo the PromQL string escaping
        rx = re.compile(f"^(?:{pattern})$")
        for name in ("Cal.com", "A (b)", "Plain"):
            self.assertTrue(rx.match(name), name)
        for name in ("Calxcom", "A b", "Plainer"):
            self.assertFalse(rx.match(name), name)

    def test_queries_publish_names_only(self):
        dash = s.dashboard(PAGES["pages"][0])
        self.assertEqual(dash["uid"], "status-svc")
        exprs = [t["expr"] for p in dash["panels"] for t in p.get("targets", [])]
        self.assertEqual(len(exprs), 2)
        for expr in exprs:
            self.assertIn("by (uptime_name)", expr)
            self.assertIn('job=~"uptime_http|uptime_tcp"', expr)

    def test_check_detects_stale_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pages = tmp / "pages.json"
            pages.write_text(json.dumps(PAGES))
            args = ["--pages", str(pages), "--out", str(tmp / "out")]
            self.assertEqual(s.main(args + ["--check"]), 1)
            self.assertEqual(s.main(args), 0)
            self.assertEqual(s.main(args + ["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
