#!/usr/bin/env python3
"""Qualify the app-data transport against the real Restic image.

The unit tests replace Restic with stand-ins. This runs the genuine backup,
dump, restore and refusal paths with the image pinned in stacks/restic, on a
disposable repository and synthetic data. It needs a Docker context of its own,
such as a rootless engine, because the transport addresses a container named
`restic`. It never uses the default context or an existing container.

  scripts/qualify-mylar-restic.py --context ci [--scratch DIR]

Put --scratch on the filesystem type to qualify; the default is ~/.cache.
"""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / 'stacks/mylar3/config/standalone_launch_host')]
import comic_appdata_restic_primitives as t  # noqa: E402
import comic_reader_backup_primitives as primitives  # noqa: E402

parser = argparse.ArgumentParser(description='Qualify the app-data transport against the real Restic image')
parser.add_argument('--context', required=True)
parser.add_argument('--scratch', type=Path, default=Path.home() / '.cache')
args = parser.parse_args()
IMAGE = re.search(r'^\s*image:\s*(\S+)', (ROOT / 'stacks/restic/docker-compose.yml').read_text(), re.M)[1]


def docker(*a, check=True):
    return subprocess.run(('/usr/bin/docker', *a), capture_output=True, text=True, check=check)


def endpoint(name):
    return docker('context', 'inspect', name, '-f', '{{.Endpoints.docker.Host}}').stdout.strip()


# DOCKER_HOST would override the chosen context for every transport command.
os.environ.pop('DOCKER_HOST', None)
chosen, default = (endpoint(name) for name in (args.context, 'default'))
if not chosen.startswith('unix://'):
    sys.exit('Refusing a remote Docker engine: use a local context')
# /var/run and /run are usually the same socket, so compare files, not text.
if Path(chosen[7:]).resolve() == Path(default.removeprefix('unix://')).resolve():
    sys.exit('Refusing the default Docker engine: use a separate context')
os.environ['DOCKER_CONTEXT'] = args.context
if docker('ps', '-aq', '--filter', 'name=^restic$').stdout.strip():
    sys.exit('A container named restic already exists in this context')

results = []


def case(name, fn):
    try:
        detail = fn()
        results.append(True)
        print('PASS', name, detail or '', flush=True)
    except Exception as e:
        results.append(False)
        print('FAIL', name, type(e).__name__, e, flush=True)
        traceback.print_exc()


def release(r):
    t.appdata_release_restore(r['restore_custody'])
    t.appdata_release_ancestors(r['output_ancestors'])
    t.appdata_release_ancestors(r['mount_custody'])
    os.close(r['snapshot_fd'])


with tempfile.TemporaryDirectory(dir=args.scratch, prefix='restic-qualify-') as tmp:
    base = Path(tmp).resolve()
    repo = base / 'repo'
    cache = base / 'cache'
    ops = base / 'ops'
    for d in (repo, cache, ops):
        d.mkdir(mode=0o700)
    print('fs', subprocess.run(['findmnt', '-no', 'FSTYPE', '-T', tmp], capture_output=True, text=True).stdout.strip())
    container = docker(
        'create',
        '--name',
        'restic',
        '--network',
        'none',
        '--entrypoint',
        'sleep',
        '--stop-timeout',
        '1',
        '-e',
        'RESTIC_REPOSITORY=/repository',
        '-e',
        'RESTIC_PASSWORD=disposable-fixture',
        '-e',
        'RESTIC_CACHE_DIR=/cache',
        '-v',
        f'{repo}:/repository',
        '-v',
        f'{cache}:/cache',
        IMAGE,
        '3600',
    ).stdout.strip()
    try:
        docker('start', container)
        print(docker('exec', 'restic', 'restic', 'version').stdout.strip())
        docker('exec', 'restic', 'restic', 'init')
        scopes = []
        for role in ('native_config', 'worker_state', 'reader_config'):
            root = base / 'src' / role
            root.mkdir(parents=True)
            (root / 'settings.json').write_bytes(b'{"placeholder":true}')
            (root / 'empty').mkdir()
            with sqlite3.connect(root / 'app.sqlite') as c:
                c.execute('create table a(v)')
                c.execute('insert into a values(1)')
            c.close()
            if role != 'reader_config':
                held = root / ('cache/.mylar-pack-held' if role == 'native_config' else 'held')
                held.mkdir(parents=True)
                (held / 'original.cbz').write_bytes(b'PK\x03\x04ORIGINAL PAYLOAD')
            if role == 'native_config':
                (root / 'large.bin').write_bytes(os.urandom(96 * 1024**2))
            rows, _ = primitives.inventory(root, 'tree')
            scopes.append(dict(role=role, root=str(root), records=rows))
        index = t.appdata_make_index(scopes)
        deadline = lambda: time.monotonic() + 300

        def genuine():
            began = time.monotonic()
            r = t.appdata_restic_backup(index, ops / 'ok', deadline=deadline())
            assert r['media_copies'] == 0 and r['app_files'] == 7, r['app_files']
            assert not list((ops / 'ok').rglob('*.cbz'))
            assert (Path(r['restore_root']) / 'native_config/large.bin').read_bytes() == (
                base / 'src/native_config/large.bin'
            ).read_bytes()
            t.appdata_close_restore(r['restore_custody'])
            t.appdata_close_ancestors(r['mount_custody'])
            release(r)
            return f"{r['artifact_bytes']} bytes in {time.monotonic() - began:.1f}s"

        case('genuine backup, dump, restore and closure', genuine)

        def forgotten():
            r = t.appdata_restic_backup(index, ops / 'forgotten', deadline=deadline())
            docker('exec', 'restic', 'restic', 'forget', r['snapshot_id'])
            try:
                try:
                    same = t.appdata_signature(Path(r['snapshot_path']).lstat()) == r['snapshot_signature9']
                except FileNotFoundError:
                    same = False
                assert not same, 'forgotten snapshot still passes'
            finally:
                release(r)

        case('forgotten snapshot is detected by its path', forgotten)

        def locked():
            holder = subprocess.Popen(
                ('/usr/bin/docker', 'exec', '-i', 'restic', 'restic', 'backup', '--stdin', '--stdin-filename', 'x'),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                end = time.monotonic() + 30
                while not list((repo / 'locks').iterdir()):
                    assert time.monotonic() < end
                    time.sleep(0.1)
                top = docker('top', 'restic', '-eo', 'pid,comm').stdout
                assert any(l.split()[1:] == ['restic'] for l in top.splitlines()[1:]), top
                try:
                    t.appdata_restic_backup(index, ops / 'locked', deadline=deadline())
                except t.Held as e:
                    assert str(e) == 'restic-existing-operation', e
                else:
                    raise AssertionError('accepted a locked repository')
                assert not (ops / 'locked').exists()
            finally:
                holder.stdin.close()
                holder.wait(60)
            return 'and docker top reports the restic process'

        case('existing repository lock refused', locked)

        def restarted():
            def kill():
                end = time.monotonic() + 60
                while time.monotonic() < end and not list((repo / 'locks').iterdir()):
                    time.sleep(0.02)
                docker('restart', '-t', '0', 'restic')

            th = threading.Thread(target=kill)
            th.start()
            try:
                r = t.appdata_restic_backup(index, ops / 'restarted', deadline=deadline())
            except (t.Held, OSError) as e:
                # A refusal before the stream starts would not prove anything about the restart.
                assert str(e) not in ('restic-existing-operation', 'restic-appdata-capacity'), e
                return f'{type(e).__name__}: {e}'
            else:
                release(r)
                raise AssertionError('restart went unnoticed')
            finally:
                th.join()

        case('container restart mid-operation refused', restarted)

        def stale():
            # A killed restic leaves its lock; the next operation holds until the operator clears it.
            try:
                t.appdata_restic_backup(index, ops / 'stale', deadline=deadline())
            except t.Held as e:
                assert str(e) == 'restic-existing-operation', e
            else:
                raise AssertionError('a stale lock was ignored')
            docker('exec', 'restic', 'restic', 'unlock')
            release(t.appdata_restic_backup(index, ops / 'unlocked', deadline=deadline()))

        case('stale lock holds until it is cleared', stale)
    finally:
        docker('rm', '-f', container, check=False)
sys.exit(not all(results))
