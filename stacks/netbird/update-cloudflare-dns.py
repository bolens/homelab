#!/usr/bin/env python3
"""Update one existing DNS-only NetBird A record when this site's WAN IP changes."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import stat
import sys
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("redirect refused")


def update(args):
    info = args.token_env_file.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077 or not stat.S_ISREG(info.st_mode):
        raise ValueError("credentials must be an owner-only regular file")
    lines = [line.split("=", 1)[1].strip() for line in args.token_env_file.read_text().splitlines()
             if line.startswith("CLOUDFLARE_API_TOKEN=")]
    if len(lines) != 1:
        raise ValueError("expected one token assignment")
    token = lines[0]
    if token[:1] in {"'", '"'} and token[-1:] == token[:1]:
        token = token[1:-1]
    if not token or any(c.isspace() for c in token):
        raise ValueError("invalid token")
    opener = urllib.request.build_opener(NoRedirect)
    # The updater must run behind the same WAN connection as NetBird.
    with opener.open("https://api.ipify.org", timeout=20) as response:
        address = str(ipaddress.IPv4Address(response.read(128).decode().strip()))
    if not ipaddress.ip_address(address).is_global:
        raise ValueError("WAN address must be public")
    url = "https://api.cloudflare.com/client/v4/zones/" + args.zone_id + "/dns_records/" + args.record_id

    def request(body=None):
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token,
                                                  "Content-Type": "application/json"},
                                     data=json.dumps(body).encode() if body else None,
                                     method="PATCH" if body else "GET")
        with opener.open(req, timeout=20) as response:
            result = json.load(response)
        if not result.get("success"):
            raise ValueError("Cloudflare request failed")
        return result["result"]

    current = request()
    if (current["name"] != args.hostname or current["type"] != "A"
            or current["proxied"] is not False):
        raise ValueError("record identity or DNS-only policy changed")
    if current["content"] == address:
        print("NetBird DNS is current.")
        return
    updated = request({"content": address})
    if updated["content"] != address:
        raise ValueError("DNS update was not confirmed")
    print("Updated NetBird DNS to the current WAN address.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token-env-file", type=Path, required=True)
    parser.add_argument("--zone-id", required=True)
    parser.add_argument("--record-id", required=True)
    parser.add_argument("--hostname", required=True)
    args = parser.parse_args()
    try:
        update(args)
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError):
        print("DNS update failed. Check credentials, connectivity and record identity.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
