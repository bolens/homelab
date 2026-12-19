"""kuma_to_prometheus.py conversion fixtures; no Kuma database needed."""

import csv
import io
from pathlib import Path
import tempfile
import unittest

import kuma_to_prometheus as k

FIELDS = ["name", "type", "grp", "active", "interval", "retry_interval", "maxretries", "url",
          "host", "port", "docker_container", "json_path", "expected_value", "status_codes",
          "max_redirects", "timeout", "maintenance"]


def row(**kw):
    base = dict.fromkeys(FIELDS, "")
    base.update(active="1", interval="60", status_codes='["200-299"]', max_redirects="10")
    base.update(kw)
    return base


class ConvertTests(unittest.TestCase):
    def convert(self, *rows):
        return k.convert(list(rows), "private.test", "Grove daily backup pause")

    def test_domain_is_replaced_and_grove_maintenance_sets_host(self):
        http, _, _, _ = self.convert(row(name="App", type="http", grp="Media",
                                         url="https://app.private.test/health",
                                         maintenance="Grove daily backup pause"))
        (labels, items), = http.items()
        self.assertEqual(labels, ("Media", "grove-host", "http_2xx", 60))
        self.assertEqual(items, [("https://app.example.com/health", "App")])

    def test_modules_follow_status_and_redirect_rules(self):
        cases = {('["302"]', "0"): "uptime_http_302_noredirect",
                 ('["200-299"]', "0"): "uptime_http_2xx_noredirect",
                 ('["200-299","300-399","401"]', "10"): "uptime_http_2xx_3xx_401"}
        for (codes, redirects), module in cases.items():
            http, _, _, _ = self.convert(row(name="A", type="http", url="http://a:80/",
                                             status_codes=codes, max_redirects=redirects))
            self.assertEqual(next(iter(http))[2], module)
        http, _, _, _ = self.convert(row(name="G", type="json-query", url="http://g/api",
                                         json_path="database", expected_value="ok"))
        self.assertEqual(next(iter(http))[2], "uptime_json_database_ok")

    def test_foreign_hosts_and_query_strings_are_refused(self):
        for url in ("https://other.example.net/", "https://app.private.test/?token=<query>"):
            with self.assertRaises(ValueError):
                self.convert(row(name="X", type="http", url=url))

    def test_push_docker_inactive_and_retired_rows(self):
        _, tcp, containers, parity = self.convert(
            row(name="grove-host: nzbget", type="push"),
            row(name="Restic Backup", type="push"),
            row(name="Container: db", type="docker", docker_container="db"),
            row(name="Relay", type="port", host="smtp-relay", port="587"),
            row(name="Old", type="http", active="0", url="https://old.private.test"),
            row(name="Headscale", type="http", url="https://h.private.test/health"))
        self.assertEqual(containers, {"grove-host": {"nzbget"}, "bamboo-host": {"db"}})
        self.assertEqual(list(tcp.values()), [[("smtp-relay:587", "Relay")]])
        notes = {r[1]: r[3:] for r in parity}
        self.assertIn("NzbgetFailureDigestUndelivered", notes["grove-host: nzbget"][1])
        self.assertEqual(notes["Old"], ("not migrated", "inactive in Kuma"))
        self.assertEqual(notes["Headscale"][0], "not migrated")
        with self.assertRaises(ValueError):
            self.convert(row(name="mystery", type="push"))

    def test_main_writes_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            buf = io.StringIO()
            w = csv.DictWriter(buf, FIELDS, delimiter="\t")
            w.writeheader()
            w.writerow(row(name="App", type="http", grp="G", url="https://app.private.test"))
            (tmp / "export.tsv").write_text(buf.getvalue())
            pages = tmp / "status.json"
            pages.write_text('{"pages": [{"slug": "s", "groups": [{"name": "G", "monitors": ["App"]}]}]}')
            rc = k.main([str(tmp / "export.tsv"), "--domain", "private.test", "--status-pages", str(pages),
                         "--out", str(tmp), "--containers-out", str(tmp / "c")])
            self.assertEqual(rc, 0)
            text = (tmp / "uptime-http-targets.yml.example").read_text()
            self.assertIn('"https://app.example.com"', text)
            self.assertIn('uptime_name: "App"', text)
            pages.write_text('{"pages": [{"slug": "s", "groups": [{"name": "G", "monitors": ["Gone"]}]}]}')
            rc = k.main([str(tmp / "export.tsv"), "--domain", "private.test", "--status-pages", str(pages),
                         "--out", str(tmp), "--containers-out", str(tmp / "c")])
            self.assertEqual(rc, 1)
            self.assertNotIn("private.test", text + (tmp / "PARITY.md").read_text())


if __name__ == "__main__":
    unittest.main()
