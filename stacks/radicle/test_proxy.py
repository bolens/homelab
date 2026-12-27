import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("radicle_server", pathlib.Path(__file__).with_name("server.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ProxyPathTests(unittest.TestCase):
    def test_plain_api_paths_are_forwarded_canonically(self):
        for raw, expected in [("/api/v1", "/api/v1"), ("/api/v1/", "/api/v1"),
                              ("/api/v1/repos/rad:z3gq/commits?page=0&perPage=30",
                               "/api/v1/repos/rad:z3gq/commits?page=0&perPage=30")]:
            with self.subTest(raw=raw):
                self.assertEqual(module.upstream_path(raw), expected)

    def test_other_routes_hosts_and_encodings_are_refused(self):
        for raw in ["/api/v2/node", "/api", "/apix/v1", "//evil.invalid/api/v1", "http://evil.invalid/api/v1",
                    "/api/v1/../admin", "/api/v1/./node", "/api/v1/%2e%2e/admin", "/api/v1/a%2fb",
                    "/api/v1//node", "/api/v1/node#x", "/api/v1/node?x=%0d%0a", "/api/v1/n ode",
                    "/api/v1/node?a=<b>", "/api/v1/" + "a" * 5000]:
            with self.subTest(raw=raw):
                self.assertIsNone(module.upstream_path(raw))


if __name__ == "__main__":
    unittest.main()
