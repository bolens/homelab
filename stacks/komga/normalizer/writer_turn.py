"""Bounded scheduling priority; existing Writer and publication checks own rights."""
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import re
import secrets
import stat
import threading
import time

NAME = 'worker-discovery-v1.request'
MAX_SECONDS = 300
_LOCAL = threading.local()
_RECOVERY = ('normalizer-v1.pending', 'tagger-v2.pending', 'release-v1.pending',
             'normalizer-state-adoption-v1.pending', 'negative-retirement-v1.pending',
             'negative-retirement-v1.terminal-pending', 'archive-repair-v1.pending',
             'archive-repair-v1.terminal-pending')


class TurnError(RuntimeError):
    pass


def _now():
    return time.monotonic_ns()


def _boot():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def _binding(writer):
    writer.validate_root()
    return list(writer.root_identity + writer.lock_identity)


def _signature(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
            value.st_ctime_ns, value.st_mode, value.st_uid, value.st_gid, value.st_nlink)


def _read(writer, *, strict=False):
    writer.validate_root()
    try:
        fd = os.open(writer.root / NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError:
        if strict:
            raise TurnError('Unknown scheduling request retained') from None
        return None
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                or not 0 < info.st_size <= 2048):
            raise ValueError()
        raw = os.read(fd, 2049)
        value = json.loads(raw)
        if (type(value) is not dict or set(value) != {'version', 'nonce', 'boot', 'created', 'expires', 'writer'}
                or type(value['version']) is not int or value['version'] != 1
                or type(value['nonce']) is not str or not re.fullmatch('[a-f0-9]{32}', value['nonce'])
                or type(value['boot']) is not str or not re.fullmatch('[a-f0-9-]{36}', value['boot'])
                or type(value['created']) is not int or type(value['expires']) is not int
                or not 0 <= value['created'] < value['expires'] <= value['created'] + MAX_SECONDS * 10**9
                or type(value['writer']) is not list or len(value['writer']) != 4
                or any(type(n) is not int or n < 0 for n in value['writer'])
                or json.dumps(value, sort_keys=True, separators=(',', ':')).encode() != raw
                or _signature(os.fstat(fd)) != _signature(info)
                or _signature(os.lstat(writer.root / NAME)) != _signature(info)):
            raise ValueError()
        return value, raw, _signature(info)
    except (ValueError, TypeError, KeyError, OSError):
        if strict:
            raise TurnError('Unknown scheduling request retained') from None
        return None
    finally:
        os.close(fd)


def pending(writer):
    entry = _read(writer)
    if entry is None:
        return False
    value = entry[0]
    return (value['boot'] == _boot() and value['writer'] == _binding(writer)
            and value['created'] <= _now() < value['expires'])


def _unlink(writer, signature):
    writer.validate_root()
    directory = os.open(writer.root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        if ((os.fstat(directory).st_dev, os.fstat(directory).st_ino) != writer.root_identity
                or _signature(os.stat(NAME, dir_fd=directory, follow_symlinks=False)) != signature):
            raise TurnError('Scheduling request changed; retained for review')
        os.unlink(NAME, dir_fd=directory)
        os.fsync(directory)
    finally:
        os.close(directory)


class Turn:
    def __init__(self, writer):
        self.writer = writer
        self.fd = None
        self.held = 0

    def __enter__(self):
        if getattr(_LOCAL, 'turn', None) is not None:
            raise TurnError('Nested worker turn refused')
        for name in _RECOVERY:
            if os.path.lexists(self.writer.root / name):
                raise TurnError('Existing recovery requires its owning operation')
        old = _read(self.writer, strict=True)
        if old is not None:
            value = old[0]
            stale = value['boot'] != _boot() or (value['writer'] == _binding(self.writer) and _now() >= value['expires'])
            if not stale:
                raise TurnError('Existing scheduling request retained')
            _unlink(self.writer, old[2])
        created = _now()
        value = dict(version=1, nonce=secrets.token_hex(16), boot=_boot(), created=created,
                     expires=created + MAX_SECONDS * 10**9, writer=_binding(self.writer))
        self.raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
        self.expires = value['expires']
        self.fd = os.open(self.writer.root / NAME, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            with os.fdopen(os.dup(self.fd), 'wb') as output:
                output.write(self.raw)
                output.flush()
                os.fsync(output.fileno())
            self.signature = _signature(os.fstat(self.fd))
            _LOCAL.turn = self
            self.check()
            return self
        except BaseException:
            _LOCAL.turn = None
            try:_unlink(self.writer, _signature(os.fstat(self.fd)))
            finally:os.close(self.fd)
            raise

    def check(self, writer=None):
        entry = _read(self.writer, strict=True)
        if (entry is None or entry[1] != self.raw or entry[2] != self.signature
                or _signature(os.fstat(self.fd)) != self.signature
                or (writer is not None and _binding(writer) != _binding(self.writer))
                or _now() >= self.expires):
            raise TurnError('Worker turn expired or changed; no new admission')

    def remaining(self):
        self.check()
        return (self.expires - _now()) / 10**9

    def __exit__(self, kind, error, traceback):
        _LOCAL.turn = None
        try:
            entry = _read(self.writer, strict=True)
            if entry is None or entry[1] != self.raw or entry[2] != self.signature:
                raise TurnError('Scheduling request changed; retained for review')
            _unlink(self.writer, self.signature)
        finally:
            os.close(self.fd)


def current():
    return getattr(_LOCAL, 'turn', None)


def owns_writer():
    turn = current()
    return bool(turn and turn.held)


@contextmanager
def worker_hold(writer, *, timeout=0, **flags):
    turn = current()
    if turn:
        turn.check(writer)
        timeout = min(180, turn.remaining())
    with writer.hold(timeout=timeout, **flags):
        if turn:
            turn.check(writer)
            turn.held += 1
        try:yield writer
        finally:
            if turn:turn.held -= 1


@contextmanager
def priority(enabled):
    previous = getattr(_LOCAL, 'priority', False)
    _LOCAL.priority = previous or enabled is True
    try:yield
    finally:_LOCAL.priority = previous


def is_priority():
    return getattr(_LOCAL, 'priority', False)


def _pause(seconds):
    time.sleep(seconds)


@contextmanager
def native_hold(writer, *, priority=False, timeout=180, **flags):
    try:
        from .media_writer import Busy, deny_negative_phase
    except ImportError:
        from media_writer import Busy, deny_negative_phase
    nested = bool(getattr(writer.local[1], 'depth', 0))
    deadline = time.monotonic() + timeout
    request_until = None
    while True:
        requested = pending(writer)
        if requested and not priority and not nested:
            if request_until is None:
                entry = _read(writer)
                request_until = entry[0]['expires'] if entry else _now()
            if _now() < request_until:
                # Observe scheduling before waiting on raw exclusion, then
                # recheck under Writer. No rights come from this observation.
                _pause(min(0.05, max(0, (request_until - _now()) / 10**9)))
                deadline = time.monotonic() + timeout
                continue
        with ExitStack() as admitted:
            try:
                admitted.enter_context(writer.hold(timeout=0, **flags))
            except Busy:
                # Durable recovery holds are admission refusals, not contention.
                # These observations can only refuse; the real hold owns admission.
                deny_negative_phase(writer.root)
                for policy, purpose in (('allow_pending', {}),
                                        ('allow_tagger_pending', {'tagger': True}),
                                        ('allow_release_pending', {'release': True})):
                    if not flags.get(policy, False) and writer.fenced(**purpose):
                        raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise
                _pause(min(0.05, remaining))
                continue
            if (priority or nested or not pending(writer)
                    or (request_until is not None and _now() >= request_until)):
                yield writer
                return
            if request_until is None:
                entry = _read(writer)
                request_until = entry[0]['expires'] if entry else _now()
        # Only failed lock entry is retried. Body or exit failures propagate.
        # A replacement cannot extend the original scheduling deadline.
        deadline = time.monotonic() + timeout
