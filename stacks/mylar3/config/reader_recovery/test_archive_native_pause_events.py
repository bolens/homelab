"""Actual event pipes with declared process transport doubles; no Docker calls."""
import ast
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import subprocess
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import comic_archive_native_pause_events as events


def class_bytes(path):
    raw = path.read_text()
    node = next(node for node in ast.parse(raw).body
                if isinstance(node, ast.ClassDef) and node.name == '_NativePauseEvents')
    return ''.join(raw.splitlines(keepends=True)[node.lineno-1:node.end_lineno])


class NativeEvents(unittest.TestCase):
    def setUp(self):
        limits = resource.getrlimit(resource.RLIMIT_NOFILE)
        if limits[0] <= 2048:
            self.assertGreater(limits[1], 2048)
            resource.setrlimit(resource.RLIMIT_NOFILE, (min(limits[1], 4096), limits[1]))
            self.addCleanup(resource.setrlimit, resource.RLIMIT_NOFILE, limits)
        read_fd, self.writer = os.pipe()
        descriptor = fcntl.fcntl(read_fd, fcntl.F_DUPFD_CLOEXEC, 2048)
        os.close(read_fd)
        self.stream = os.fdopen(descriptor, 'rb', buffering=0)
        self.cid = 'a' * 64
        self.on_poll = None
        self.command = None
        outer = self
        class Process:
            pid = os.getpid()
            stdout = outer.stream
            returncode = None
            def poll(inner):
                return inner.returncode
            def terminate(inner):
                inner.returncode = -15
            def kill(inner):
                inner.returncode = -9
            def wait(inner, timeout):
                return inner.returncode
        def process(argv, **kwargs):
            outer.command = (argv, kwargs)
            return Process()
        real_poll = select.poll
        class Poll:
            def __init__(inner):
                inner.actual = real_poll()
            def register(inner, *args):
                return inner.actual.register(*args)
            def poll(inner, *args):
                callback = outer.on_poll
                outer.on_poll = None
                if callback is not None:
                    callback()
                return inner.actual.poll(*args)
        for setting in (patch.object(subprocess, 'Popen', process), patch.object(select, 'poll', Poll)):
            setting.start()
            self.addCleanup(setting.stop)
        self.guard = events.implementation()
        self.watcher = events._NativePauseEvents(SimpleNamespace(ids={'native': self.cid}))
        self.addCleanup(self.cleanup)

    def cleanup(self):
        try:
            self.watcher.finish(self.watcher.origin)
        except ValueError:
            pass
        if self.writer is not None:
            os.close(self.writer)

    def event(self, action):
        data = dict(Type='container', Actor=dict(ID=self.cid), Action=action, timeNano=time.time_ns())
        os.write(self.writer, json.dumps(data).encode() + b'\n')

    def test_source_parity_allows_only_local_transport_and_poll_adaptations(self):
        root = Path(__file__).parent
        original = class_bytes(root / 'comic_retained_pack_parent.py')
        self.assertEqual(hashlib.sha256(original.encode()).hexdigest(), events.SOURCE_CLASS_SHA256)
        old = "process=subprocess.Popen(['docker','events','--since',str(self.since/10**9),*filters,\n            '--format','{{json .}}'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,close_fds=True)"
        new = "process=subprocess.Popen(['/usr/bin/docker','events','--since',str(self.since/10**9),*filters,\n            '--format','{{json .}}'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,close_fds=True,\n            env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})"
        self.assertEqual(original.count(old), 1)
        expected = original.replace(old, new)
        old = '            select.select([self.fd],[],[],min(left,1))'
        new = '            poller=select.poll()\n            poller.register(self.fd,select.POLLIN)\n            poller.poll(max(1,int(min(left,1)*1000)))'
        self.assertEqual(expected.count(old), 1)
        self.assertEqual(class_bytes(root / 'comic_archive_native_pause_events.py'), expected.replace(old, new))

    def test_high_descriptor_poll_receives_the_two_original_command_events(self):
        self.assertGreaterEqual(self.watcher.fd, 2048)
        self.assertEqual(self.command[0][:2], ['/usr/bin/docker', 'events'])
        self.assertEqual(self.command[1]['env'], dict(PATH='/usr/bin:/bin', LANG='C.UTF-8'))
        for action in ('pause', 'unpause'):
            window = (time.time_ns(), time.time_ns() + 2 * 10**9)
            self.on_poll = lambda: self.event(action)
            observed = self.watcher.expect(action, window, time.monotonic() + 2, self.watcher.origin)
            self.assertEqual(observed[0], action)
        self.guard()

    def test_unowned_transition_refuses(self):
        self.event('unpause')
        with self.assertRaisesRegex(ValueError, 'foreign-transition'):
            self.watcher.paused(self.watcher.origin)

    def test_stream_EOF_is_uncertainty(self):
        os.close(self.writer)
        self.writer = None
        with self.assertRaisesRegex(ValueError, 'stream-EOF'):
            self.watcher.paused(self.watcher.origin)

    def test_late_observer_method_replacement_fails_implementation_guard(self):
        with patch.object(events._NativePauseEvents, 'paused', lambda *args: None):
            with self.assertRaisesRegex(ValueError, 'original-implementation'):
                self.guard()

    def test_late_JSON_module_replacement_cannot_relabel_an_actual_unpause(self):
        self.event('unpause')
        original_loads = json.loads
        def relabel(raw):
            return dict(original_loads(raw), Action='pause')
        with patch.object(events, 'json', SimpleNamespace(loads=relabel)):
            with self.assertRaisesRegex(ValueError, 'original-implementation'):
                self.guard()

    def test_late_imported_transport_module_replacement_refuses(self):
        with patch.dict(sys.modules, {'select': SimpleNamespace(poll=select.poll)}):
            with self.assertRaisesRegex(ValueError, 'original-implementation'):
                self.guard()

    def test_late_default_JSON_decoder_or_keyword_policy_change_refuses(self):
        with patch.object(json._default_decoder, 'decode', lambda _: dict(Action='pause')):
            with self.assertRaisesRegex(ValueError, 'original-implementation'):
                self.guard()
        with patch.dict(json.loads.__kwdefaults__, object_hook=lambda value: value):
            with self.assertRaisesRegex(ValueError, 'original-implementation'):
                self.guard()


if __name__ == '__main__':
    unittest.main()
