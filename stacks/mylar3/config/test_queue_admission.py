"""Background queues must enter real admission before consuming work."""
from contextlib import contextmanager
from pathlib import Path
from queue import Queue
import ast
import importlib.util
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import patch_queue_admission
import queue_admission


class QueueAdmissionTest(unittest.TestCase):
    def setUp(self):
        self.held = False
        self.events = []
        queue_admission._LIBRARY_CURSOR = 0
        @contextmanager
        def operation():
            self.events.append('enter')
            self.held = True
            try:
                yield
            finally:
                self.held = False
                self.events.append('release')
        self.native = SimpleNamespace(publication_mode=lambda: True, operation=operation)
        self.app = SimpleNamespace(native_writers=self.native, logger=Mock())
        self.app.media_writer = SimpleNamespace(Busy=RuntimeError)
        self.modules = patch.dict(sys.modules, {'mylar': self.app})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.sleep = patch.object(queue_admission.time, 'sleep')
        self.pause = self.sleep.start()
        self.addCleanup(self.sleep.stop)

    def test_search_orchestration_and_pacing_do_not_hold_admission(self):
        item = {'issueid': '10'}
        def process(actual, queue):
            self.assertFalse(self.held)
            self.assertIs(actual, item)
            self.events.append('process')
            return 'done'
        self.assertEqual(queue_admission.search(item, Queue(), process), 'done')
        self.assertEqual(self.events, ['process'])
        self.pause.assert_called_once_with(5)

    def test_refusal_preserves_same_item_without_entering_processing(self):
        self.native.operation = Mock(side_effect=RuntimeError('private detail'))
        queue = Queue()
        process = Mock()
        item = {'issueid': '10'}
        queue_admission.search(item, queue, queue_admission.admitted(process))
        self.assertIs(queue.get_nowait(), item)
        process.assert_not_called()
        self.assertNotIn('private detail', str(self.app.logger.mock_calls))

    def test_ddl_selection_begin_and_priority_share_admission(self):
        queue = Queue()
        item = {'id': '1'}
        queue.put(item)
        def take(q):
            self.assertTrue(self.held)
            self.events.append('take')
            return q.get_nowait()
        def begin(callback, actual, q):
            self.assertTrue(self.held)
            self.events.append('begin')
            return callback(actual, q)
        def started(actual):
            self.assertTrue(self.held)
            self.events.append('started')
        self.app.workflow = SimpleNamespace(ddl_begin=begin)
        self.assertIs(queue_admission.ddl_take(queue, SimpleNamespace(take=take, started=started), lambda *_: True), item)
        self.assertEqual(self.events, ['enter', 'take', 'begin', 'started', 'release'])

    def test_ddl_refusal_does_not_take_or_spend_attempt(self):
        self.native.operation = Mock(side_effect=RuntimeError('held'))
        schedule = Mock()
        self.assertIsNone(queue_admission.ddl_take(Queue(), schedule, Mock()))
        schedule.take.assert_not_called()
        schedule.started.assert_not_called()

    def test_exit_does_not_begin_download(self):
        self.app.workflow = Mock()
        schedule = SimpleNamespace(take=lambda _: 'exit', started=Mock())
        self.assertEqual(queue_admission.ddl_take(Queue(), schedule, Mock()), 'exit')
        self.app.workflow.ddl_begin.assert_not_called()
        schedule.started.assert_not_called()

    def test_nzb_ownership_runs_inside_admission_but_polling_runs_after_release(self):
        def take(queue):
            self.assertTrue(self.held)
            return queue.get_nowait()
        queue = Queue()
        queue.put({'issueid': '10'})
        self.assertEqual(queue_admission.nzb_take(queue, take), {'issueid': '10'})
        self.assertFalse(self.held)

    def test_nzb_admission_refusal_retries_without_removing_item(self):
        real = self.native.operation
        self.native.operation = Mock(side_effect=[RuntimeError('held'), real()])
        queue = Queue()
        item = {'issueid': '10'}
        queue.put(item)
        take = Mock(side_effect=lambda q: q.get_nowait())
        self.assertIs(queue_admission.nzb_take(queue, take), item)
        take.assert_called_once()

    def test_nzb_final_refusal_preserves_removed_item_before_retry(self):
        @contextmanager
        def final_refusal():
            yield
            raise RuntimeError('changed authority')
        real = self.native.operation
        self.native.operation = Mock(side_effect=[final_refusal(), real()])
        queue = Queue()
        item = {'issueid': '10'}
        queue.put(item)
        self.assertIs(queue_admission.nzb_take(queue, lambda q: q.get_nowait()), item)
        self.assertTrue(queue.empty())

    def test_wanted_scan_waits_for_active_search_without_clearing_its_lock(self):
        self.app.SEARCHLOCK = True
        def release(_):
            self.assertFalse(self.held)
            self.assertTrue(self.app.SEARCHLOCK)
            self.app.SEARCHLOCK = False
        self.pause.side_effect = release
        callback = Mock(return_value='queued')
        self.assertEqual(queue_admission.wanted_search(callback)(), 'queued')
        callback.assert_called_once_with(issueid=None, new=False, rsschecker=None, manual=False)
        self.pause.assert_called_once_with(5)

    def test_individual_and_rss_search_preserve_existing_admission_and_flags(self):
        callback = Mock(return_value='result')
        self.assertEqual(queue_admission.wanted_search(callback)(issueid='10'), 'result')
        self.assertEqual(queue_admission.wanted_search(callback)(rsschecker='yes'), 'result')
        self.assertEqual(self.events, [])

    def test_legacy_processing_does_not_require_writer(self):
        self.native.publication_mode = lambda: False
        queue_admission.search({}, Queue(), lambda *_: self.assertFalse(self.held))
        self.assertEqual(self.events, [])

    def test_library_observation_is_bounded_and_rotates_without_rechecking_all_files(self):
        rows = [dict(IssueID=str(i).zfill(3), ComicLocation='/library', Location=str(i), Status='Downloaded')
                for i in range(40)]
        present = Mock(return_value=True)
        self.app.library_status = SimpleNamespace(catalog_rows=lambda _: rows, present=present)
        journal = SimpleNamespace(get=lambda *_: ['039'])
        first, current, seen = queue_admission.library_observations(None, journal)
        self.assertEqual(len(first), 16)
        self.assertEqual(present.call_count, 16)
        self.assertIn('039', current)
        self.assertEqual(seen, ['039'])
        second, _, _ = queue_admission.library_observations(None, journal)
        self.assertTrue({r['IssueID'] for r in first}.isdisjoint(r['IssueID'] for r in second))

    def test_missing_checked_and_deleted_entries_leave_observation_set(self):
        self.app.library_status = SimpleNamespace(catalog_rows=lambda _: [dict(IssueID='1',
            ComicLocation='/library', Location='one', Status='Downloaded')], present=lambda *_: False)
        rows, current, _ = queue_admission.library_observations(None, SimpleNamespace(get=lambda *_: ['1', 'deleted']))
        self.assertEqual(rows, [])
        self.assertEqual(current, set())

    @unittest.skipUnless(os.environ.get('MYLAR_SEARCH_QUEUE_SOURCE'), 'installed queue source required')
    def test_installed_wanted_search_reaches_provider_under_admission(self):
        source = Path(os.environ['MYLAR_SEARCH_QUEUE_SOURCE']).read_text()
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == '_search_queue_item')
        def admitted(*_args, **_kwargs):
            self.assertTrue(self.held)
        workflow = SimpleNamespace(safe_queue_item=queue_admission.admitted(lambda *_: admitted() or False))
        self.app.PACK_ISSUEIDS_DONT_QUEUE = {}
        self.app.SEARCHLOCK = False
        self.app.filers = SimpleNamespace(FileHandlers=lambda **_: SimpleNamespace(walk_the_walk=lambda: {'status': False}))
        self.app.search = SimpleNamespace(searchforissue=Mock(side_effect=lambda *_a, **_k: self.assertFalse(self.held)))
        namespace = {'mylar': self.app, 'workflow': workflow, 'time': queue_admission.time,
                     'logger': self.app.logger}
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<installed-search-queue>', 'exec'), namespace)
        queue_admission.search({'issueid': '10', 'comicid': '20'}, Queue(), namespace['_search_queue_item'])
        self.app.search.searchforissue.assert_called_once_with('10', manual=False)


class QueuePatchTest(unittest.TestCase):
    def test_search_wraps_complete_item_and_preserves_idle_branch(self):
        source = '''def search_queue(queue):
    while True:
        if ready:
            item = queue.get()
            if workflow.safe_queue_item(item, queue):
                continue

            gumbo_line = True
            process(item)
        else:
            time.sleep(5)
'''
        result = patch_queue_admission.search(source)
        self.assertEqual(result, patch_queue_admission.search(result))
        self.assertIn('queue_admission.search(item, queue, _search_queue_item)', result)
        self.assertIn('    process(item)', result)
        self.assertIn('        else:\n            time.sleep(5)', result)


class StateAdmissionTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        import queue_control
        self.control = queue_control
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.held = False
        self.enters = 0
        self.body_calls = 0
        class Busy(Exception):
            pass
        self.Busy = Busy
        @contextmanager
        def operation():
            self.enters += 1
            self.held = True
            try:
                yield
            finally:
                self.held = False
        self.native = SimpleNamespace(active=lambda: self.held, publication_mode=lambda: True, operation=operation)
        self.app = SimpleNamespace(native_writers=self.native, media_writer=SimpleNamespace(Busy=Busy),
                                   queue_admission=queue_admission, DATA_DIR=self.temp.name)
        self.state = queue_control.Store(self.temp.name)
        self.item = dict(id='1', issueid='2', mainlink='release', link_type='GC-Main')
        self.state.begin(self.item)
        patches = [patch.dict(sys.modules, {'mylar': self.app,
                    'mylar.publication_guard': SimpleNamespace(Unavailable=ValueError)}),
                   patch.object(queue_control, '__package__', 'mylar'),
                   patch.object(queue_control, '__spec__', importlib.util.spec_from_file_location('mylar.queue_control', queue_control.__file__)),
                   patch.object(queue_control, '_STORE', self.state),
                   patch.object(queue_admission.time, 'sleep')]
        for context in patches:
            context.start()
            self.addCleanup(context.stop)

    def test_completion_takes_admission_but_direct_store_remains_guarded(self):
        with self.assertRaisesRegex(ValueError, 'Outer native admission'):
            self.control.store()
        self.control.finish(self.item, {'success': True})
        self.assertEqual(self.enters, 1)
        self.assertTrue(self.control.Store(self.temp.name).data['items']['1']['completed'])
        self.assertFalse(self.held)

    def test_only_failed_entry_is_retried(self):
        original = self.native.operation
        @contextmanager
        def contended():
            if not self.body_calls:
                self.body_calls += 1
                raise self.Busy()
            with original():
                yield
        self.native.operation = contended
        body = Mock(return_value='done')
        self.assertEqual(queue_admission.state_call(body), 'done')
        body.assert_called_once_with()
        queue_admission.time.sleep.assert_called_once_with(5)

    def test_body_and_exit_busy_are_never_replayed(self):
        body = Mock(side_effect=self.Busy())
        with self.assertRaises(self.Busy):
            queue_admission.state_call(body)
        body.assert_called_once_with()
        @contextmanager
        def exit_busy():
            yield
            raise self.Busy()
        self.native.operation = exit_busy
        body = Mock()
        with self.assertRaises(self.Busy):
            queue_admission.state_call(body)
        body.assert_called_once_with()
        queue_admission.time.sleep.assert_not_called()

    def test_inherited_admission_is_not_reopened(self):
        self.held = True
        self.control.stop_retry(self.item, lookup_failed=True)
        self.assertEqual(self.enters, 0)
        self.assertEqual(self.state.data['items']['1']['retry_stopped'], 'lookup_failed')

    def test_optional_progress_checks_turn_before_and_under_raw_exclusion(self):
        calls = []
        @contextmanager
        def hold(**flags):
            calls.append(flags)
            yield
        writer = SimpleNamespace(hold=hold)
        self.native.owner = lambda: writer
        requested = Mock(side_effect=[False, True])
        self.app.writer_turn = SimpleNamespace(pending=requested)
        self.assertFalse(self.control.observe_download('1', 10))
        self.assertEqual(self.enters, 0)
        self.assertEqual(self.state.data['items']['1']['bytes'], 0)
        self.assertEqual(calls[0]['timeout'], 0)
        requested.side_effect = None
        requested.return_value = False
        self.state.data['items']['1']['sample_time'] -= 3
        self.assertTrue(self.control.observe_download('1', 10))
        self.assertEqual(self.enters, 1)
        self.assertEqual(self.state.data['items']['1']['bytes'], 10)

    def test_optional_progress_skips_raw_contention_but_propagates_proof_failure(self):
        @contextmanager
        def busy(**flags):
            raise self.Busy()
            yield
        self.native.owner = lambda: SimpleNamespace(hold=busy)
        self.app.writer_turn = SimpleNamespace(pending=lambda _: False)
        self.assertFalse(self.control.observe_download('1', 10))
        self.assertEqual(self.enters, 0)
        @contextmanager
        def free(**flags):
            yield
        self.native.owner = lambda: SimpleNamespace(hold=free)
        self.native.operation = Mock(side_effect=ValueError('proof refused'))
        with self.assertRaisesRegex(ValueError, 'proof refused'):
            self.control.observe_download('1', 10)


if __name__ == '__main__':
    unittest.main()
