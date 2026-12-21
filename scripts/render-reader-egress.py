#!/usr/bin/env python3
"""Render a scoped nftables policy from private reader IP and fixed MAC identities.

Does not inspect Docker, install policy, or change host networking.
"""
import argparse
import ipaddress
import json
from pathlib import Path
import re


def render(config):
    addresses = sorted({str(ipaddress.IPv4Address(value)) for value in config['source_ipv4']})
    if not addresses:
        raise ValueError('at least one reader source address is required')
    blocked = sorted({str(ipaddress.IPv4Network(value)) for value in config['deny_ipv4_cidrs']})
    if not blocked:
        raise ValueError('at least one denied destination network is required')
    macs = sorted(set(config['source_macs']))
    if not macs or any(not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', value) for value in macs):
        raise ValueError('valid, statically bound source MAC addresses are required')
    exceptions = []
    for item in config.get('allow_tcp', []):
        source = str(ipaddress.IPv4Address(item['source']))
        port = int(item['port'])
        if source not in addresses or not 1 <= port <= 65535:
            raise ValueError('TCP exceptions require a protected source and valid port')
        if 'destination_mac' in item:
            destination = item['destination_mac']
            if destination not in macs or 'destination' in item:
                raise ValueError('MAC exceptions require exactly one protected destination MAC')
            exceptions.append(f'        ip saddr {source} ether daddr {destination} tcp dport {port} counter accept')
        else:
            destination = str(ipaddress.IPv4Address(item['destination']))
            exceptions.append(f'        ip saddr {source} ip daddr {destination} tcp dport {port} counter accept')
    lines = [
        '# Generated from private static endpoint bindings. Only the two owning tables are replaced.',
        # destroy, not flush: "flush table" keeps set elements, so stale
        # addresses would survive every reload. One nft -f run is atomic.
        'destroy table inet homelab_reader_egress',
        'table inet homelab_reader_egress {',
        '    set sources { type ipv4_addr; elements = { ' + ', '.join(addresses) + ' }; }',
        '    set blocked { type ipv4_addr; flags interval; auto-merge; elements = { ' + ', '.join(blocked) + ' }; }',
        '    set reader_macs { type ether_addr; elements = { ' + ', '.join(macs) + ' }; }',
        '    chain forward {',
        '        type filter hook forward priority -10; policy accept;',
        '        ether saddr @reader_macs meta nfproto ipv6 counter drop',
        '        ether saddr @reader_macs ct state established,related accept',
        '        ip saddr @sources ct state established,related accept',
        *exceptions,
        '        ether saddr @reader_macs ip daddr @blocked counter drop',
        '        ip saddr @sources ip daddr @blocked counter drop',
        '    }',
        '    chain host_input {',
        '        type filter hook input priority -10; policy accept;',
        '        ether saddr @reader_macs meta nfproto ipv6 counter drop',
        '        ether saddr @reader_macs ct state established,related accept',
        '        ip saddr @sources ct state established,related accept',
        '        ether saddr @reader_macs counter drop',
        '        ip saddr @sources counter drop',
        '    }',
        '}',
        '',
    ]
    # Native bridge filtering covers same-bridge peers without changing global
    # br_netfilter behavior for unrelated workloads. Conntrack is required.
    bridge = lines[2:-1]
    bridge = [line.replace('table inet homelab_reader_egress', 'table bridge homelab_reader_egress') for line in bridge]
    host_start = next(i for i, line in enumerate(bridge) if 'chain host_input' in line)
    bridge = bridge[:host_start] + ['}', '']
    bridge = [line.replace('meta nfproto ipv6', 'ether type ip6') for line in bridge]
    lines += ['destroy table bridge homelab_reader_egress', *bridge]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    policy = render(json.loads(args.config.read_text()))
    args.output.write_text(policy)
    args.output.chmod(0o600)


if __name__ == '__main__':
    main()
