#!/usr/bin/env python3
"""Keep Mylar source hash pins generated instead of hand-maintained.

Mylar's Root helpers load code only after checking its SHA-256, and several
JSON manifests list the hashes of reviewed sources. One edit changes a file's
hash, which changes every file pinning it, and so on. This tool owns that
cascade:

  --scan   record which tracked file each existing pin refers to (PIN-MAP.json);
           run it on a consistent tree, such as a clean checkout of main
  --write  after edits, rewrite every recorded pin to its target's current hash,
           repeating until nothing changes, then rescan for new pins
  --check  fail if any recorded pin is stale or the map is out of date

A pin is any 64-hex string in a tracked .py or .json file under stacks/mylar3
that equals the SHA-256 of a tracked file there. "Tracked" includes new,
not-yet-staged source files (UNSTAGED_SUFFIXES) that Git does not ignore, so
results do not depend on what is staged; other untracked files are left out. Historical records keep the
hashes of earlier versions on purpose and are never rewritten.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCOPE = 'stacks/mylar3'
MAP = ROOT / SCOPE / 'config' / 'PIN-MAP.json'
CONFIG = ROOT / SCOPE / 'config'
SOURCES = CONFIG / 'SOURCES.json'
HEX = re.compile(r'(?<![0-9a-f])([0-9a-f]{64})(?![0-9a-f])')
# Records of earlier source versions; their hashes must not follow edits.
HISTORICAL = re.compile(r'(historical|evidence-history|/_negative_reader_fixtures/|'
                        r'/reader_proof_install_fixtures/|/_terminal_reconstruction_fixtures/)')
FIXTURE = re.compile(r'(/_[a-z_]*fixtures/|/[a-z_]*fixtures/|/fixture_)')


GIT_LOCATION = {'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_PREFIX', 'GIT_COMMON_DIR'}


class PinError(Exception):
    pass


UNSTAGED_SUFFIXES = ('.py', '.json', '.md')


def tracked():
    # Hooks export GIT_DIR/GIT_INDEX_FILE, which would override -C.
    env = {k: v for k, v in os.environ.items() if k not in GIT_LOCATION}

    def listed(*options):
        out = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z', *options, SCOPE],
                             capture_output=True, check=True, env=env).stdout
        return {p for p in out.decode().split('\0') if p and (ROOT / p).is_file()}
    # New source files count before they are staged; stray scratch (*.orig,
    # *.rej, editor files) never enters SOURCES.json or the pin scan.
    new = {p for p in listed('--others', '--exclude-standard') if p.endswith(UNSTAGED_SUFFIXES)}
    return sorted(listed('--cached') | new)


def digest(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def containers(files):
    return [f for f in files if f.endswith(('.py', '.json')) and not HISTORICAL.search('/' + f)
            and (ROOT / f) not in (MAP, SOURCES)]


def sources_document(files):
    """SOURCES.json: reviewed hashes of every tracked config file (SOURCE-TRUST.md)."""
    prefix = SCOPE + '/config/'
    hashes = {f[len(prefix):]: digest(f) for f in files
              if f.startswith(prefix) and (ROOT / f) not in (MAP, SOURCES)}
    # Records, not a path-keyed map: secret scanners read "*api*.py": "<hex>" as a key.
    rows = [{'path': name, 'sha256': value} for name, value in sorted(hashes.items())]
    return (json.dumps({'version': 2, 'files': rows}, indent=1) + '\n').encode()


def scan(files):
    by_hash = {}
    for rel in files:
        by_hash.setdefault(digest(rel), []).append(rel)
    pins = {}
    for rel in containers(files):
        if (ROOT / rel) == SOURCES:
            continue
        for value in set(HEX.findall((ROOT / rel).read_text(errors='replace'))):
            if value in by_hash and rel not in by_hash[value]:
                pins[(rel, value)] = sorted(by_hash[value])
    return [dict(container=c, targets=t, sha256=v) for (c, v), t in sorted(pins.items())]


def load_map():
    if not MAP.exists():
        raise PinError(f'{MAP.relative_to(ROOT)} is missing; run --scan on a consistent tree')
    return json.loads(MAP.read_text())['pins']


def save_map(pins):
    MAP.write_text(json.dumps({'version': 1, 'generator': 'scripts/refresh-mylar-pins.py',
                               'pins': pins}, indent=1) + '\n')


def current(entry, pending=None):
    """The hash a pin should hold, counting edits not yet written (``pending``)."""
    pending = pending or {}

    def hashed(target):
        if target in pending:
            return hashlib.sha256(pending[target].encode()).hexdigest()
        return digest(target)

    present = [t for t in entry['targets'] if t in pending or (ROOT / t).is_file()]
    values = {hashed(t) for t in present}
    if not values:
        raise PinError(f"{entry['container']}: pinned file {entry['targets'][0]} no longer exists")
    if len(values) > 1:
        # Fixture snapshots copy a real source; a pin outside fixtures means the source.
        real = [t for t in present if not FIXTURE.search('/' + t)]
        if len(real) == 1:
            return hashed(real[0])
        raise PinError(f"{entry['container']}: identical files {entry['targets']} have diverged; "
                       'decide which one it pins and rescan')
    return values.pop()


def live(pins):
    """Drop pins whose target was deleted and whose container no longer holds them."""
    kept = []
    for entry in pins:
        if not any((ROOT / t).is_file() for t in entry['targets']):
            path = ROOT / entry['container']
            if path.is_file() and entry['sha256'] in path.read_text():
                raise PinError(f"{entry['container']}: pinned file {entry['targets'][0]} no longer exists")
            continue
        kept.append(entry)
    return kept


def write(limit=50):
    """Move every stale pin to a fixed point in memory, then write files once."""
    pins = live(load_map())
    texts = {}

    def text(container):
        if container not in texts:
            texts[container] = (ROOT / container).read_bytes().decode()
        return texts[container]

    for _ in range(limit):
        changed = False
        for entry in pins:
            new = current(entry, texts)
            if new == entry['sha256']:
                continue
            body = text(entry['container'])
            if entry['sha256'] not in body:
                raise PinError(f"{entry['container']}: recorded pin {entry['sha256'][:12]} not found")
            old = entry['sha256']
            texts[entry['container']] = body.replace(old, new)
            # Other entries in this container pinning the same old value move too.
            for other in pins:
                if other['container'] == entry['container'] and other['sha256'] == old:
                    other['sha256'] = new
            changed = True
        if not changed:
            break
    else:
        raise PinError('pins did not reach a fixed point; check for a pin cycle')
    for container, body in texts.items():
        if (ROOT / container).read_bytes() != body.encode():
            (ROOT / container).write_bytes(body.encode())
    files = tracked()
    SOURCES.write_bytes(sources_document(files))
    save_map(scan(files))
    return pins


def check():
    recorded = load_map()
    pins = live(recorded)
    if len(pins) != len(recorded):
        print('PIN-MAP.json lists pins to deleted files: run scripts/refresh-mylar-pins.py --write', file=sys.stderr)
        return 1
    stale = [e for e in pins if current(e) != e['sha256']]
    for entry in stale:
        print(f"stale pin: {entry['container']} -> {entry['targets'][0]}", file=sys.stderr)
    files = tracked()
    if not SOURCES.exists() or SOURCES.read_bytes() != sources_document(files):
        print('SOURCES.json is out of date: run scripts/refresh-mylar-pins.py --write', file=sys.stderr)
        return 1
    fresh = scan(files)
    if not stale and fresh != pins:
        print('PIN-MAP.json is out of date: run scripts/refresh-mylar-pins.py --write', file=sys.stderr)
        return 1
    return 1 if stale else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--scan', action='store_true')
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        if args.scan:
            files = tracked()
            SOURCES.write_bytes(sources_document(files))
            pins = scan(files)
            save_map(pins)
            print(f'recorded {len(pins)} pins')
        elif args.write:
            write()
            print('pins refreshed')
        else:
            return check()
    except PinError as error:
        print(f'refresh-mylar-pins: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
