import unittest
from server import safe_status


class StatusTests(unittest.TestCase):
    def test_private_fields_are_excluded(self):
        result = safe_status({"secret_keys": ["DO_NOT_EXPOSE"], "rpc_key": "DO_NOT_EXPOSE",
            "config": {"private_key": "DO_NOT_EXPOSE"},
            "attachment": {"state": "Attached", "secret_key": "DO_NOT_EXPOSE"},
            "network": {"started": True, "peers": [{"secret": "DO_NOT_EXPOSE"}]},
            "interfaces": [{"name": "peer", "rxb": 12, "rpc_key": "DO_NOT_EXPOSE"}]})
        self.assertNotIn("DO_NOT_EXPOSE", str(result))
