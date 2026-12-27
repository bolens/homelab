import importlib.util
import pathlib
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("status_panel", pathlib.Path(__file__).with_name("server.py"))
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)


class StatusBoundaryTests(unittest.TestCase):
    def test_native_fields_are_allowlisted(self):
        own = {"build_version": "test", "address": "200::1", "PrivateKey": "must-not-leave", "key": "also-omitted"}
        peers = {"peers": [{"uri": "tls://user:password@peer"}]}
        with patch.object(panel, "query", side_effect=[own, peers]) as query:
            result = panel.status()
        self.assertEqual(result, {"self": {"build_version": "test", "address": "200::1"}, "peer_count": 1})
        self.assertEqual([x.args[0] for x in query.call_args_list], ["getself", "getpeers"])

    def test_mutation_command_is_refused_before_socket_access(self):
        with self.assertRaises(ValueError):
            panel.query("addpeer")

    def test_http_refuses_mutations_and_arbitrary_paths(self):
        server = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = "http://127.0.0.1:" + str(server.server_port)
        try:
            for path, data, code in [("/api/status", b"addpeer", 501), ("/api/getself", None, 404), ("/api/status?request=addpeer", None, 404)]:
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(urllib.request.Request(base + path, data=data), timeout=2)
                self.assertEqual(error.exception.code, code)
                error.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
