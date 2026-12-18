"""Owned Native pause for the archive app-data backup (spec 023 T034)."""
import copy
import json
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import comic_reader_lifecycle_parent as p  # noqa: E402

NATIVE, READER, WORKER = 'a' * 64, 'b' * 64, 'c' * 64


def state(status='running', paused=False):
    return {'Status': status, 'Running': status in ('running', 'paused'), 'Paused': paused, 'Restarting': False,
            'OOMKilled': False, 'Dead': False, 'Pid': 41, 'ExitCode': 0, 'Error': '',
            'StartedAt': '2026-12-17T00:00:00Z', 'FinishedAt': '0001-01-01T00:00:00Z'}


class Engine:
    """Applies pause/unpause to one in-memory Native row and records argv."""
    def __init__(self):
        self.calls = []
        self.native = {'Id': NATIVE, 'State': state()}
        self.events = []
        self.lose_ack = False

    def run(self, args, seconds):
        self.calls.append(list(args))
        if args[0] == 'inspect':
            return json.dumps([copy.deepcopy(self.native)]).encode()
        if args[0] in ('pause', 'unpause'):
            paused = args[0] == 'pause'
            self.native['State'] = state('paused' if paused else 'running', paused)
            self.events.append({'Type': 'container', 'Action': args[0], 'Actor': {'ID': NATIVE},
                                'timeNano': time.time_ns()})
            if self.lose_ack:
                raise p.Held('engine-ACK-unknown-no-replay')
            return (NATIVE + '\n').encode()
        if args[0] == 'events':
            return b''.join(json.dumps(e).encode() + b'\n' for e in self.events)
        raise AssertionError(args)


class OwnedPause(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        owner = object.__new__(p.LifecycleParent)
        owner.engine = self.engine
        owner.plan = {'held_native': {'id': NATIVE}, 'reader': {'id': READER}, 'held_worker': {'id': WORKER}}
        owner.baselines = {'held_native': {'Id': NATIVE, 'State': state()}}
        owner.deadline = time.monotonic() + 30
        owner.left = lambda: 30
        owner.phase = 'backup'
        owner.thread = threading.get_ident()
        self.emitted = []
        owner.emit = lambda name, document: self.emitted.append((name, document))
        owner.event_start = str(time.time_ns() // 10**9 - 1)
        self.owner = owner
        guard = patch.object(p, 'owner_root_guard', lambda: None)
        guard.start()
        self.addCleanup(guard.stop)

    def test_pause_then_release_is_owned_and_observed(self):
        self.owner.native_pause()
        self.assertEqual(self.engine.native['State']['Status'], 'paused')
        self.owner.events()
        self.owner.native_release()
        self.assertEqual(self.engine.native['State']['Status'], 'running')
        self.owner.events()
        self.assertEqual([c[0] for c in self.engine.calls if c[0] in ('pause', 'unpause')], ['pause', 'unpause'])

    def test_pause_intent_is_durable_before_the_command(self):
        def run(args, seconds, original=self.engine.run):
            if args[0] == 'pause':self.assertEqual([name for name, _ in self.emitted], ['native-pause-intent.json'])
            return original(args, seconds)
        self.engine.run = run
        self.owner.native_pause()
        self.assertEqual(self.emitted[0][1]['container'], NATIVE)

    def test_release_is_sent_after_the_operation_deadline(self):
        self.owner.native_pause()
        def expired():
            raise p.Held('parent-lifetime')
        self.owner.left = expired
        timeouts = []
        def run(args, seconds, original=self.engine.run):
            timeouts.append((args[0], seconds)); return original(args, seconds)
        self.engine.run = run
        self.owner.native_release()
        self.assertEqual(self.engine.native['State']['Status'], 'running')
        self.assertIn(('unpause', p.NATIVE_RELEASE_SECONDS), timeouts)

    def test_paused_lifecycle_is_the_original_incarnation_paused(self):
        value = p.paused_lifecycle({'State': state()})
        self.assertEqual(value, p.lifecycle_state({'State': state('paused', True)}))
        with self.assertRaisesRegex(p.Held, 'native-pause-original-running'):
            p.paused_lifecycle({'State': state('paused', True)})

    def test_pause_runs_once(self):
        self.owner.native_pause()
        with self.assertRaisesRegex(p.Held, 'native-pause-once'):
            self.owner.native_pause()

    def test_release_requires_own_pause(self):
        with self.assertRaisesRegex(p.Held, 'native-owned-pause-required'):
            self.owner.native_release()

    def test_lost_pause_ACK_can_still_be_released(self):
        self.engine.lose_ack = True
        with self.assertRaises(p.Held):
            self.owner.native_pause()
        self.engine.lose_ack = False
        self.owner.native_release()
        self.owner.events()
        self.assertEqual(self.engine.native['State']['Status'], 'running')

    def test_foreign_unpause_is_refused(self):
        self.owner.native_pause()
        self.engine.events.append({'Type': 'container', 'Action': 'unpause', 'Actor': {'ID': NATIVE},
                                   'timeNano': time.time_ns()})
        with self.assertRaisesRegex(p.Held, 'native-unowned-pause-event|native-pause-event-window'):
            self.owner.events()

    def test_pause_event_outside_its_window_is_refused(self):
        self.owner.native_pause()
        self.engine.events[0]['timeNano'] = 1
        with self.assertRaisesRegex(p.Held, 'native-pause-event-window'):
            self.owner.events()

    def test_missing_owned_event_is_refused(self):
        self.owner.native_pause()
        self.engine.events.clear()
        with self.assertRaisesRegex(p.Held, 'native-owned-pause-event-missing'):
            self.owner.events()

    def test_unowned_pause_without_any_window_is_refused(self):
        self.engine.events.append({'Type': 'container', 'Action': 'pause', 'Actor': {'ID': NATIVE},
                                   'timeNano': time.time_ns()})
        with self.assertRaisesRegex(p.Held, 'native-unowned-pause-event'):
            self.owner.events()

    def test_scoped_engine_accepts_only_exact_pause_argv(self):
        calls = []

        def run(argv, **kwargs):
            calls.append(argv)
            return p.subprocess.CompletedProcess(argv, 0, (NATIVE + '\n').encode(), b'')

        engine = p.ScopedDocker()
        with patch.object(p, 'nfs_remote_guard', lambda _: None), patch.object(p.subprocess, 'run', run):
            engine.run(['pause', NATIVE], 5)
            engine.run(['unpause', NATIVE], 5)
            for argv in (['pause'], ['pause', 'native'], ['pause', NATIVE, NATIVE], ['kill', NATIVE]):
                with self.subTest(argv=argv), self.assertRaisesRegex(p.Held, 'engine-command'):
                    engine.run(argv, 5)
        self.assertEqual([argv[len(p.DOCKER):] for argv in calls], [['pause', NATIVE], ['unpause', NATIVE]])


if __name__ == '__main__':
    unittest.main()
