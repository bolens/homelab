"""Verified source access from one manifest and one trusted hash.

See SOURCE-TRUST.md. A caller holds only the SHA-256 of SOURCES.json (the trust
root). Every read goes through descriptors opened without following links, is
bounded, is hashed against the manifest and keeps its nine-field signature so
`verify_unchanged()` can prove nothing moved afterwards.
"""
import hashlib
import json
import os
import re
import stat
import sys
import types

MANIFEST = 'SOURCES.json'
MAX_FILE = 8 * 1024 ** 2
MAX_MANIFEST = 4 * 1024 ** 2
_HEX = re.compile('[0-9a-f]{64}')


class Held(ValueError):
    """A source could not be proven to be the reviewed bytes."""


def _need(ok, reason):
    if not ok:
        raise Held(reason)


def _nine(z):
    return (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns,
            z.st_mode, z.st_uid, z.st_gid, z.st_nlink)


def _five(z):
    return (z.st_dev, z.st_ino, z.st_mode, z.st_uid, z.st_gid)


def _parts(name):
    _need(type(name) is str and name and not name.startswith('/'), 'source-name')
    parts = name.split('/')
    _need(all(p not in ('', '.', '..') for p in parts), 'source-name')
    return parts


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, 'source-manifest-duplicate')
        result[key] = value
    return result


class Sources:
    """Reviewed files below `root`, as listed by a manifest with hash `trust_root`."""

    def __init__(self, root, trust_root):
        _need(type(trust_root) is str and _HEX.fullmatch(trust_root) is not None, 'source-trust-root')
        root = os.fspath(root)
        _need(os.path.isabs(root), 'source-root-absolute')
        self.root = os.path.normpath(root)
        self._nodes = {}
        self._files = {}
        self._root_fd = self._open_root()
        try:
            raw = self._read(MANIFEST, MAX_MANIFEST)
            _need(hashlib.sha256(raw).hexdigest() == trust_root, 'source-manifest-trust-root')
            document = json.loads(raw, object_pairs_hook=_unique)
            _need(type(document) is dict and set(document) == {'version', 'files'}
                  and document['version'] == 2 and type(document['files']) is list, 'source-manifest-shape')
            hashes = {}
            for row in document['files']:
                _need(type(row) is dict and set(row) == {'path', 'sha256'}, 'source-manifest-entry')
                _parts(row['path'])
                _need(type(row['sha256']) is str and _HEX.fullmatch(row['sha256']) is not None, 'source-manifest-entry')
                _need(row['path'] not in hashes, 'source-manifest-duplicate')
                hashes[row['path']] = row['sha256']
            self._hashes = hashes
            self.trust_root = trust_root
        except BaseException:
            os.close(self._root_fd)
            raise

    def close(self):
        if self._root_fd is not None:
            os.close(self._root_fd)
            self._root_fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _open_root(self):
        fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        path = '/'
        self._nodes[path] = _five(os.fstat(fd))
        try:
            for part in self.root.split('/')[1:]:
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                os.close(fd)
                fd = nxt
                path = os.path.join(path, part)
                self._nodes[path] = _five(os.fstat(fd))
        except BaseException:
            os.close(fd)
            raise
        return fd

    def _read(self, name, limit):
        _need(self._root_fd is not None, 'source-closed')
        parts = _parts(name)
        fd = os.dup(self._root_fd)
        path = self.root
        try:
            for part in parts[:-1]:
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                os.close(fd)
                fd = nxt
                path = os.path.join(path, part)
                node = _five(os.fstat(fd))
                _need(self._nodes.setdefault(path, node) == node, 'source-directory-changed')
            leaf = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        finally:
            os.close(fd)
        try:
            before = _nine(os.fstat(leaf))
            _need(stat.S_ISREG(before[5]) and before[8] == 1 and 0 < before[2] <= limit, 'source-file-shape')
            chunks, remaining = [], before[2]
            while remaining:
                block = os.read(leaf, min(remaining, 65536))
                _need(bool(block), 'source-file-length')
                chunks.append(block)
                remaining -= len(block)
            _need(os.read(leaf, 1) == b'', 'source-file-length')
            _need(_nine(os.fstat(leaf)) == before, 'source-file-changed-during-read')
        finally:
            os.close(leaf)
        full = os.path.join(self.root, name)
        _need(self._files.setdefault(full, before) == before, 'source-file-replaced')
        return b''.join(chunks)

    def sha256(self, name):
        """The reviewed hash of `name`, for checks across a process boundary."""
        _parts(name)
        _need(name in self._hashes, 'source-not-reviewed')
        return self._hashes[name]

    def read(self, name):
        """Verified bytes of a reviewed file."""
        expected = self.sha256(name)
        raw = self._read(name, MAX_FILE)
        _need(hashlib.sha256(raw).hexdigest() == expected, 'source-hash')
        return raw

    def load(self, name, module_name=None, *, register=True, namespace=None):
        """Execute a reviewed Python file as a module and return it."""
        _need(name.endswith('.py'), 'source-not-python')
        raw = self.read(name)
        key = module_name or name.rsplit('/', 1)[-1][:-3]
        module = types.ModuleType(key)
        module.__file__ = os.path.join(self.root, name)
        module.__source_trust__ = self
        if namespace:
            module.__dict__.update(namespace)
        if register:
            sys.modules[key] = module
        exec(compile(raw, module.__file__, 'exec'), module.__dict__)
        return module

    def verify_unchanged(self):
        """Prove every directory and file read so far is still the one read."""
        for path, value in self._nodes.items():
            _need(_five(os.lstat(path)) == value, 'source-directory-final')
        for path, value in self._files.items():
            _need(_nine(os.lstat(path)) == value, 'source-file-final')


def manifest_document(hashes):
    """Canonical SOURCES.json bytes for a {relative path: sha256} mapping."""
    for name, value in hashes.items():
        _parts(name)
        _need(_HEX.fullmatch(value) is not None, 'source-manifest-entry')
    rows = [{'path': name, 'sha256': value} for name, value in sorted(hashes.items())]
    return (json.dumps({'version': 2, 'files': rows}, indent=1) + '\n').encode()
