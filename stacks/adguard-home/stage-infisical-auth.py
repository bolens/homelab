#!/usr/bin/env python3
"""Stage or check AdGuard's unchanged users YAML fragment without editing its config."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

KEYS = {role: 'ADGUARD_' + role.upper() + '_USERS_YAML_BASE64' for role in ('primary', 'secondary')}


def users_fragment(config):
    lines = config.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if re.match(rb'^users[ \t]*:', line)]
    if len(starts) != 1:
        raise ValueError('expected exactly one top-level users section')
    start = starts[0]
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip() and not lines[i].startswith((b' ', b'\t', b'#', b'\r', b'\n'))), len(lines))
    return b''.join(lines[start:end])


def read_cache(path, role):
    cache = json.loads(path.read_text())
    if set(cache) != {'schema', 'role', 'users_yaml_base64', 'sha256'} or cache['schema'] != 1 or cache['role'] != role:
        raise ValueError('unexpected cache schema or instance role')
    raw = base64.b64decode(cache['users_yaml_base64'], validate=True)
    if not raw or len(raw) > 1024 * 1024 or users_fragment(raw) != raw:
        raise ValueError('invalid users fragment')
    if hashlib.sha256(raw).hexdigest() != cache['sha256']:
        raise ValueError('cache checksum mismatch')
    return raw


def check(cache, config, role):
    if read_cache(cache, role) != users_fragment(config.read_bytes()):
        raise ValueError('cache differs from configuration; review credential changes')


def stage(args):
    info = args.output.parent.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('cache directory must be owner-only')
    command = ['infisical', '--domain=' + args.domain, '--telemetry=false', '--silent']
    if args.profile:
        command.append('--profile=' + args.profile)
    result = subprocess.run(command + ['sm', 'export', '--projectId=' + args.project_id, '--env=prod',
                            '--path=/', '--format=json', '--expand=false', '--include-imports=false'],
                            capture_output=True, timeout=120, check=True)
    rows = json.loads(result.stdout)
    values = {row['key']: row['value'] for row in rows}
    if len(values) != len(rows) or set(values) != set(KEYS.values()):
        raise ValueError('expected both instance authentication fragments')
    encoded = values[KEYS[args.role]]
    raw = base64.b64decode(encoded, validate=True)
    if not raw or len(raw) > 1024 * 1024 or users_fragment(raw) != raw:
        raise ValueError('invalid users fragment')
    cache = {'schema': 1, 'role': args.role, 'users_yaml_base64': encoded,
             'sha256': hashlib.sha256(raw).hexdigest()}
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            json.dump(cache, stream)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        args.output.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=KEYS, required=True)
    parser.add_argument('--project-id')
    parser.add_argument('--domain')
    parser.add_argument('--profile')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check-cache', type=Path)
    parser.add_argument('--config', type=Path)
    args = parser.parse_args()
    try:
        if args.check_cache:
            if not args.config:
                raise ValueError('configuration required')
            check(args.check_cache, args.config, args.role)
        else:
            if not args.project_id or not args.domain or not args.domain.startswith('https://') or not args.output:
                raise ValueError('project, HTTPS domain and output required')
            stage(args)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print('AdGuard auth-cache check failed. Review CLI access, role, keys and configuration privately.', file=sys.stderr)
        return 1
    print('AdGuard authentication cache verified privately. Configuration and containers are unchanged.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
