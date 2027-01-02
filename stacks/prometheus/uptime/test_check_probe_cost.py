import contextlib
import io
import unittest

import check_probe_cost as c

MODULES = {
    "page": {"prober": "http", "http": {"follow_redirects": True}},
    "small": {"prober": "http", "http": {"body_size_limit": "16KB"}},
    "large": {"prober": "http", "http": {"body_size_limit": "10MB"}},
    "head": {"prober": "http", "http": {"method": "HEAD"}},
    "tcp": {"prober": "tcp"},
}


def group(module, target="https://app.example.com/"):
    return {"labels": {"__param_module": module}, "targets": [target]}


class ProbeCostTests(unittest.TestCase):
    def test_tracked_targets_are_light(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main([]), 0)

    def test_whole_page_public_probe_is_refused(self):
        for module in ("page", "large"):
            self.assertEqual(len(c.problems(MODULES, [group(module)])), 1, module)

    def test_light_modules_are_accepted(self):
        for module in ("small", "head", "tcp"):
            self.assertEqual(c.problems(MODULES, [group(module)]), [], module)

    def test_internal_target_may_download_a_page(self):
        for target in ("http://app:8080/", "http://192.0.2.10:8080/"):
            self.assertEqual(c.problems(MODULES, [group("page", target)]), [], target)

    def test_unknown_or_missing_module_is_refused(self):
        self.assertIn("unknown module", c.problems(MODULES, [group("typo")])[0])
        self.assertEqual(len(c.problems(MODULES, [{"targets": ["https://app.example.com"]}])), 1)

    def test_zero_or_unreadable_limit_is_not_a_limit(self):
        for value in (None, 0, "0", "0KB", "small"):
            self.assertIsNone(c.body_limit(value), value)
        self.assertEqual(c.body_limit("16KB"), 16384)

    def test_static_jobs_count_only_on_the_uptime_exporter(self):
        job = {"params": {"module": ["page"]},
               "static_configs": [{"targets": ["https://app.example.com"]}],
               "relabel_configs": [{"target_label": "__address__", "replacement": "blackbox-uptime:9115"}]}
        self.assertEqual(len(c.problems(MODULES, c.static_groups(job))), 1)
        job["relabel_configs"][0]["replacement"] = "blackbox-exporter:9115"
        self.assertEqual(list(c.static_groups(job)), [])


if __name__ == "__main__":
    unittest.main()
