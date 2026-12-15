#!/usr/bin/env python3
"""Fetch one instance's Unbound control certificate bundle into a new private directory."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

FILES = {'unbound_server.key', 'unbound_server.pem', 'unbound_control.key', 'unbound_control.pem'}


def decode(value):
    raw = base64.b64decode(value, validate=True)
    if len(raw) > 128 * 1024:
        raise ValueError('bundle too large')
    bundle = json.loads(raw)
    if set(bundle) != FILES:
        raise ValueError('unexpected bundle files')
    result = {}
    for name, encoded in bundle.items():
        content = base64.b64decode(encoded, validate=True)
        marker = b'PRIVATE KEY-----' if name.endswith('.key') else b'BEGIN CERTIFICATE-----'
        if not content or len(content) > 32768 or marker not in content:
            raise ValueError('invalid PEM file')
        result[name] = content
    return result


def check(directory, expected=None):
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError('control directory must be private')
    if {p.name for p in directory.iterdir()} != FILES:
        raise ValueError('unexpected control files')
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError('control file must be private and regular')
        if expected is not None and path.read_bytes() != expected[name]:
            raise ValueError('control file differs from Infisical')
    for stem in ['unbound_server', 'unbound_control']:
        key = subprocess.run(['openssl', 'pkey', '-in', str(directory / (stem + '.key')), '-pubout'], capture_output=True, check=True).stdout
        cert = subprocess.run(['openssl', 'x509', '-in', str(directory / (stem + '.pem')), '-pubkey', '-noout'], capture_output=True, check=True).stdout
        if key != cert:
            raise ValueError('certificate and key do not match')
        subprocess.run(['openssl', 'x509', '-in', str(directory / (stem + '.pem')), '-checkend', '86400', '-noout'], capture_output=True, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=['primary', 'secondary'], required=True)
    parser.add_argument('--domain')
    parser.add_argument('--profile')
    parser.add_argument('--project-id')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check-directory', type=Path)
    args = parser.parse_args()
    created = False
    try:
        if args.check_directory:
            check(args.check_directory)
        else:
            if not args.domain or not args.domain.startswith('https://') or not args.project_id or not args.output:
                raise ValueError('HTTPS domain, project and output required')
            parent = args.output.parent.stat()
            if args.output.parent.is_symlink() or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
                raise ValueError('output parent must be owner-only')
            command = ['infisical', '--domain=' + args.domain, '--telemetry=false', '--silent']
            if args.profile:
                command.append('--profile=' + args.profile)
            rows = json.loads(subprocess.run(command + ['sm', 'export', '--projectId=' + args.project_id, '--env=prod', '--path=/', '--format=json', '--expand=false', '--include-imports=false'], capture_output=True, check=True, timeout=120).stdout)
            values = {r['key']: r['value'] for r in rows}
            if len(values) != len(rows) or set(values) != {'UNBOUND_PRIMARY_CONTROL_BUNDLE_BASE64', 'UNBOUND_SECONDARY_CONTROL_BUNDLE_BASE64'}:
                raise ValueError('expected exactly two control bundles')
            bundle = decode(values['UNBOUND_' + args.role.upper() + '_CONTROL_BUNDLE_BASE64'])
            args.output.mkdir(mode=0o700)
            created = True
            for name, content in bundle.items():
                fd = os.open(args.output / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
            check(args.output, bundle)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        if created:
            shutil.rmtree(args.output)
        print('Unbound control staging failed. Review access, role and certificates privately.', file=sys.stderr)
        return 1
    print('Unbound control certificate bundle verified privately. No resolver changed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
