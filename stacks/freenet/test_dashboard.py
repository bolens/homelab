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


if __name__ == "__main__":
    unittest.main()
