"""Address-independent solver filtering with narrow shared-bridge exceptions."""
import importlib.util
from pathlib import Path
import unittest

path=Path(__file__).resolve().parents[1]/'render-reader-egress.py'
spec=importlib.util.spec_from_file_location('reader_egress',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class ReaderEgressTests(unittest.TestCase):
    def config(self):
        return {'source_ipv4':['192.0.2.10'], 'source_macs':['02:00:00:00:00:10','02:00:00:00:00:20'], 'deny_ipv4_cidrs':['10.0.0.0/8'], 'allow_tcp':[{'source':'192.0.2.10','destination_mac':'02:00:00:00:00:20','port':8191}]}
    def test_dynamic_solver_keeps_private_and_host_denial_and_established_replies(self):
        rules=module.render(self.config())
        self.assertEqual(rules.count('ether saddr @reader_macs ip daddr @blocked counter drop'),2)
        self.assertIn('ether saddr @reader_macs counter drop',rules)
        self.assertEqual(rules.count('ether saddr @reader_macs ct state established,related accept'),3)
        self.assertEqual(rules.count('ip saddr 192.0.2.10 ether daddr 02:00:00:00:00:20 tcp dport 8191 counter accept'),2)
        self.assertLess(rules.index('tcp dport 8191 counter accept'),rules.index('ether saddr @reader_macs ip daddr @blocked counter drop'))
    def test_reload_replaces_tables_so_stale_set_elements_cannot_survive(self):
        rules=module.render(self.config())
        self.assertNotIn('flush table',rules)
        for family in ('inet','bridge'):
            destroy=f'destroy table {family} homelab_reader_egress'
            self.assertEqual(rules.count(destroy),1)
            self.assertLess(rules.index(destroy),rules.index(f'table {family} homelab_reader_egress {{'))
        self.assertEqual(rules.count('table bridge homelab_reader_egress {'),1)
        self.assertNotIn('destroy table bridge homelab_reader_egress {',rules)
    def test_legacy_ip_exceptions_remain_supported(self):
        c=self.config();c['allow_tcp']=[{'source':'192.0.2.10','destination':'10.1.2.3','port':9222}]
        self.assertIn('ip saddr 192.0.2.10 ip daddr 10.1.2.3 tcp dport 9222 counter accept',module.render(c))
    def test_mac_exceptions_must_name_one_protected_destination(self):
        for change in [{'destination_mac':'02:00:00:00:00:99'},{'destination':'10.1.2.3'},{'source':'192.0.2.99'},{'port':0}]:
            c=self.config();c['allow_tcp'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):module.render(c)

if __name__=='__main__':unittest.main()
