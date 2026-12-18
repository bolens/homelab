import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("dashboard_compat", pathlib.Path(__file__).with_name("dashboard.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DashboardPatchTests(unittest.TestCase):
    def test_only_fixed_style_is_inserted(self):
        original = b'<html><head><script>untrusted="{{ dangerous }}"</script></head><body>unchanged</body></html>'
        result = module.patch(original)
        self.assertEqual(result.replace(module.STYLE, b"", 1), original)
        self.assertEqual(result.count(b'id="local-paint-compat"'), 1)

    def test_non_html_and_ambiguous_document_are_refused(self):
        for value in [b'{"value":true}', b"</head></head>"]:
            with self.assertRaises(ValueError):
                module.patch(value)


class DashboardUrlTests(unittest.TestCase):
    def test_only_the_fixed_root_with_a_plain_query_is_fetched(self):
        self.assertEqual(module.upstream_url("/"), "http://127.0.0.1:7509/")
        self.assertEqual(module.upstream_url("/?tab=peers&x=1"), "http://127.0.0.1:7509/?tab=peers&x=1")
        for raw in ["/api", "//evil.invalid/", "http://evil.invalid/", "/#x", "/?a=<b>", "/?a=b c",
                    "/?" + "a" * 5000]:
            with self.subTest(raw=raw):
                self.assertIsNone(module.upstream_url(raw))


if __name__ == "__main__":
    unittest.main()
