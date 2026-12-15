#!/usr/bin/env python3
"""Stage the unchanged Grafana encryption key into a new private Docker secret file."""
import argparse
import hashlib
import re
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def write_secret(path, value):
    parent = path.parent.stat()
    if path.parent.is_symlink() or not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError('output directory must be private and owned by the caller')
    if not isinstance(value, str) or not value or any(c in value for c in '\r\n\x00'):
        raise ValueError('secret must be a nonempty single-line value')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(value.encode())
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink()
        raise


def check_secret(path, fingerprint):
    for file in [path, fingerprint]:
        if file is None or file.is_symlink() or not file.is_file() or file.stat().st_mode & 0o077:
            raise ValueError('key and fingerprint must be private regular files')
    expected = fingerprint.read_text().strip()
    if not re.fullmatch('[a-f0-9]{64}', expected):
        raise ValueError('invalid fingerprint')
    raw = path.read_bytes()
    if not raw or any(c in raw for c in [b'\r', b'\n', b'\x00']) or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('key differs from verified cache')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain')
    parser.add_argument('--check-file', type=Path)
    parser.add_argument('--fingerprint-file', type=Path)
    parser.add_argument('--project-id')
    parser.add_argument('--profile')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.check_file:
            check_secret(args.check_file, args.fingerprint_file)
            print('Grafana encryption-key cache verified privately.')
            return 0
        if not args.domain or not args.domain.startswith('https://') or not args.project_id or not args.output:
            raise ValueError('HTTPS required')
        cmd = ['infisical', '--domain=' + args.domain, '--telemetry=false', '--silent']
        if args.profile:
            cmd.append('--profile=' + args.profile)
        rows = json.loads(subprocess.run(cmd + ['sm', 'export', '--projectId=' + args.project_id, '--env=prod', '--path=/', '--format=json', '--expand=false', '--include-imports=false'], capture_output=True, check=True, timeout=120).stdout)
        if len(rows) != 1 or rows[0]['key'] != 'GF_SECURITY_SECRET_KEY':
            raise ValueError('expected exactly the Grafana encryption key')
        write_secret(args.output, rows[0]['value'])
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print('Grafana staging failed. Review access, project, value and output privately.', file=sys.stderr)
        return 1
    print('Grafana key staged privately. No container or database changed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
