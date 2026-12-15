#!/usr/bin/env python3
"""Stage unchanged application credentials from Infisical, or verify a local cache offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ALLOWED = frozenset({'ND_LASTFM_APIKEY', 'ND_LASTFM_SECRET'})
REQUIRED = frozenset()
NATIVE = frozenset({'NAVIDROME_NATIVE_JWT_SECRET', 'NAVIDROME_NATIVE_PUBLIC_JWT_SECRET', 'NAVIDROME_NATIVE_LISTENBRAINZ_SESSIONS'})


def write_cache(path, values):
    parent = path.parent.stat()
    if path.parent.is_symlink() or not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError('cache parent must be caller-owned and private')
    if not REQUIRED <= set(values) <= ALLOWED:
        raise ValueError('unexpected or missing project keys')
    if values and set(values) != ALLOWED:
        raise ValueError('configured integration credentials must be complete')
    if any(not isinstance(v, str) or not v or any(c in v for c in '\r\n\x00') for v in values.values()):
        raise ValueError('nonempty single-line credentials required')
    # Compose parses quoted dotenv values for both interpolation and env_file.
    # Escape dollar signs so the original credential is never expanded.
    body = ''.join(k + '=' + json.dumps(values[k].replace('$', '$$'), ensure_ascii=False) + '\n' for k in sorted(values)).encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink()
        raise


def check_cache(path, fingerprint, env_inputs=()):
    for p in [path, fingerprint]:
        if p is None or p.is_symlink() or not p.is_file() or p.stat().st_mode & 0o077 or p.stat().st_uid != os.getuid():
            raise ValueError('cache and fingerprint must be private regular files')
        parent = p.parent.stat()
        if p.parent.is_symlink() or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
            raise ValueError('cache parent must be caller-owned and private')
    expected = fingerprint.read_text().strip()
    raw = path.read_bytes()
    if not re.fullmatch('[a-f0-9]{64}', expected) or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('cache differs from verified baseline')
    keys = {line.split('=', 1)[0] for line in raw.decode().splitlines()}
    if not REQUIRED <= keys <= ALLOWED:
        raise ValueError('cache key set invalid')
    if keys and keys != ALLOWED:
        raise ValueError('configured integration credentials must be complete')
    for p in env_inputs:
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            match = re.match(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=', line)
            if match and match[1] in keys:
                raise ValueError('ordinary env input shadows the canonical cache')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-id')
    parser.add_argument('--domain')
    parser.add_argument('--profile')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check-file', type=Path)
    parser.add_argument('--fingerprint-file', type=Path)
    parser.add_argument('--nonsecret-env', action='append', default=[], type=Path)
    args = parser.parse_args()
    try:
        if args.check_file:
            check_cache(args.check_file, args.fingerprint_file, args.nonsecret_env)
            print('Private local credential cache verified offline.')
            return 0
        if not args.domain or not args.domain.startswith('https://') or not args.project_id or not args.output:
            raise ValueError('HTTPS domain, project and output are required')
        cmd = ['infisical', '--domain=' + args.domain, '--telemetry=false', '--silent']
        if args.profile:
            cmd.append('--profile=' + args.profile)
        result = subprocess.run(cmd + ['sm', 'export', '--projectId=' + args.project_id, '--env=prod', '--path=/', '--format=json', '--expand=false', '--include-imports=false'], capture_output=True, check=True, timeout=120)
        rows = json.loads(result.stdout)
        values = {row['key']: row['value'] for row in rows}
        if len(values) != len(rows):
            raise ValueError('duplicate keys')
        if set(values) - ALLOWED - NATIVE:
            raise ValueError('unexpected project keys')
        write_cache(args.output, {key: value for key, value in values.items() if key in ALLOWED})
    except (OSError, ValueError, KeyError, TypeError, UnicodeError, subprocess.SubprocessError):
        print('Credential staging/check failed. Review project, private files and env inputs without disclosing values.', file=sys.stderr)
        return 1
    print('Credentials staged privately. No deployment or secret values changed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
