#!/usr/bin/env python3
"""Stage a producer-owned metrics credential without duplicating its canonical secret."""
import argparse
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


def check(cache, consumer):
    if consumer is None:
        raise ValueError('consumer required')
    for path in [cache, consumer]:
        if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError('credential files must be private and regular')
    raw = cache.read_bytes()
    if not raw or b'\x00' in raw or b'\n' in raw or b'\r' in raw:
        raise ValueError('cache must be a nonempty single-line credential')
    if consumer.read_bytes().rstrip(b'\n') != raw:
        raise ValueError('consumer differs from canonical cache')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain')
    parser.add_argument('--key')
    parser.add_argument('--check-cache', type=Path)
    parser.add_argument('--consumer', type=Path)
    parser.add_argument('--project-id')
    parser.add_argument('--profile')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.check_cache:
            check(args.check_cache, args.consumer)
            print('Prometheus consumer matches its private restart cache.')
            return 0
        if not args.domain or not args.domain.startswith('https://') or not args.project_id or not args.key or not args.output:
            raise ValueError('HTTPS required')
        cmd = ['infisical', '--domain=' + args.domain, '--telemetry=false', '--silent']
        if args.profile:
            cmd.append('--profile=' + args.profile)
        rows = json.loads(subprocess.run(cmd + ['sm', 'export', '--projectId=' + args.project_id, '--env=prod', '--path=/', '--format=json', '--expand=false', '--include-imports=false'], capture_output=True, check=True, timeout=120).stdout)
        values = {row['key']: row['value'] for row in rows}
        if len(values) != len(rows) or args.key not in values:
            raise ValueError('producer key is missing or duplicated')
        write_secret(args.output, values[args.key])
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print('Prometheus credential staging failed. Review access, project, value and output privately.', file=sys.stderr)
        return 1
    print('Producer-owned metrics token staged privately. No consumer or container changed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
