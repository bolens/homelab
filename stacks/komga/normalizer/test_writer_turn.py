"""Controlled turn ordering; no timer-based contention guesses."""
from pathlib import Path
import os
import tempfile
import threading
import unittest
from unittest.mock import patch

from media_writer import Writer, Busy
import writer_turn as turn


class TurnTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.writer=Writer(Path(self.temp.name)/'writer',create=True)

    def test_requested_worker_precedes_later_background_writer(self):
        published=threading.Event();native_checked=threading.Event()
        admit_worker=threading.Event();admitted=threading.Event()
        release_worker=threading.Event();native_ran=threading.Event()
        errors=[]
        original=turn.pending
        def observed(writer):
            value=original(writer)
            if threading.current_thread().name=='later-native' and value:
                native_checked.set()
            return value
        def worker():
            try:
                with turn.Turn(self.writer):
                    published.set()
                    if not admit_worker.wait(5):raise AssertionError('worker gate')
                    with turn.worker_hold(self.writer):
                        admitted.set()
                        if not release_worker.wait(5):raise AssertionError('release gate')
            except BaseException as error:errors.append(error)
        def native():
            try:
                with turn.native_hold(self.writer,timeout=5):native_ran.set()
            except BaseException as error:errors.append(error)
        w=threading.Thread(target=worker,name='requested-worker')
        n=threading.Thread(target=native,name='later-native')
        with patch.object(turn,'pending',side_effect=observed):
            with self.writer.hold():
                w.start()
                self.assertTrue(published.wait(5))
                n.start()
                self.assertFalse(admitted.is_set())
            self.assertTrue(native_checked.wait(5))
            admit_worker.set()
            self.assertTrue(admitted.wait(5))
            self.assertFalse(native_ran.is_set())
            release_worker.set()
            w.join(5);n.join(5)
        self.assertFalse(w.is_alive());self.assertFalse(n.is_alive())
        self.assertEqual(errors,[])
        self.assertTrue(native_ran.is_set())
        self.assertFalse((self.writer.root/turn.NAME).exists())

    def test_raw_lock_timeout_does_not_expire_a_valid_scheduling_wait(self):
        waiting=threading.Event();resume=threading.Event();ran=threading.Event();errors=[]
        def pause(seconds):
            waiting.set()
            if not resume.wait(5):raise AssertionError('scheduling release gate')
        def native():
            try:
                with turn.native_hold(self.writer,timeout=0):ran.set()
            except BaseException as error:errors.append(error)
        with patch.object(turn,'_pause',side_effect=pause):
            with self.writer.hold(),turn.Turn(self.writer):
                thread=threading.Thread(target=native);thread.start()
                self.assertTrue(waiting.wait(5))
                self.assertFalse(ran.is_set())
            resume.set();thread.join(5)
        self.assertFalse(thread.is_alive());self.assertEqual(errors,[])
        self.assertTrue(ran.is_set())

    def test_a_later_request_cannot_extend_native_original_scheduling_deadline(self):
        clock=[10**9];waiting=threading.Event();resume=threading.Event();ran=threading.Event();errors=[]
        def pause(seconds):
            waiting.set()
            if not resume.wait(5):raise AssertionError('original request release gate')
        def native():
            try:
                with turn.native_hold(self.writer,timeout=0):ran.set()
            except BaseException as error:errors.append(error)
        with patch.object(turn,'_now',side_effect=lambda:clock[0]),patch.object(turn,'_pause',side_effect=pause):
            with turn.Turn(self.writer) as first:
                original_expiry=first.expires
                thread=threading.Thread(target=native);thread.start()
                self.assertTrue(waiting.wait(5))
            clock[0]=original_expiry-1
            with turn.Turn(self.writer):
                clock[0]=original_expiry
                self.assertTrue(turn.pending(self.writer))
                resume.set();thread.join(5)
                self.assertTrue(ran.is_set())
        self.assertFalse(thread.is_alive());self.assertEqual(errors,[])

    def test_priority_api_can_run_during_turn_without_releasing_request(self):
        with turn.Turn(self.writer):
            with turn.priority(True),turn.native_hold(self.writer,priority=turn.is_priority()):
                self.assertTrue(turn.pending(self.writer))
        self.assertFalse(turn.is_priority())

    def test_nested_existing_operation_is_not_interrupted(self):
        with self.writer.hold():
            with turn.Turn(self.writer):
                with turn.native_hold(self.writer,timeout=0):
                    self.assertTrue(turn.pending(self.writer))

    def test_expired_request_grants_no_priority_or_new_worker_admission(self):
        with turn.Turn(self.writer) as owned:
            with patch.object(turn,'_now',return_value=owned.expires):
                self.assertFalse(turn.pending(self.writer))
                with turn.native_hold(self.writer,timeout=0):pass
                with self.assertRaises(turn.TurnError):
                    with turn.worker_hold(self.writer):self.fail('expired worker entered')

    def test_second_request_cannot_replace_live_original(self):
        with turn.Turn(self.writer) as owned:
            before=(self.writer.root/turn.NAME).read_bytes()
            errors=[]
            def other():
                try:
                    with self.assertRaises(turn.TurnError):
                        with turn.Turn(self.writer):self.fail('second owner')
                except BaseException as error:errors.append(error)
            thread=threading.Thread(target=other);thread.start();thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors,[])
            self.assertEqual((self.writer.root/turn.NAME).read_bytes(),before)
            owned.check()

    def test_unknown_request_is_preserved_and_grants_no_priority(self):
        path=self.writer.root/turn.NAME
        path.write_bytes(b'unknown');path.chmod(0o600)
        with self.assertRaises(turn.TurnError):
            with turn.Turn(self.writer):pass
        self.assertEqual(path.read_bytes(),b'unknown')
        self.assertFalse(turn.pending(self.writer))
        with turn.native_hold(self.writer,timeout=0):pass

    def test_replacement_is_not_removed_by_original_cleanup(self):
        path=self.writer.root/turn.NAME
        with self.assertRaises(turn.TurnError):
            with turn.Turn(self.writer) as owned:
                replacement=self.writer.root/'replacement'
                replacement.write_bytes(owned.raw);replacement.chmod(0o600)
                os.replace(replacement,path)
                with self.assertRaises(turn.TurnError):owned.check()
        self.assertTrue(path.exists())

    def test_recovery_fence_is_never_cleared_or_given_a_turn(self):
        with self.writer.hold(allow_pending=True):self.writer.mark_pending()
        original=self.writer.pending.read_bytes()
        with self.assertRaises(turn.TurnError):
            with turn.Turn(self.writer):pass
        self.assertEqual(self.writer.pending.read_bytes(),original)
        self.assertFalse((self.writer.root/turn.NAME).exists())

    def test_durable_recovery_refusal_is_not_retried_as_contention(self):
        names = ('normalizer-v1.pending', 'tagger-v2.pending', 'release-v1.pending',
                 'negative-retirement-v1.pending', 'negative-retirement-v1.terminal-pending',
                 'archive-repair-v1.pending', 'archive-repair-v1.terminal-pending')
        for name in names:
            with self.subTest(marker=name):
                path = self.writer.root/name
                path.write_bytes(b'mylar-media-writer-v1\n');path.chmod(0o600)
                try:
                    original = path.read_bytes()
                    with patch.object(turn, '_pause', side_effect=AssertionError('Recovery refusal retried')):
                        with self.assertRaises(Busy):
                            with turn.native_hold(self.writer):self.fail('Recovery body entered')
                    self.assertEqual(path.read_bytes(), original)
                finally:path.unlink()

    def test_supported_expired_request_is_reclaimed_without_application_changes(self):
        with patch.object(turn,'_now',return_value=10**9):
            with turn.Turn(self.writer) as owned:raw=owned.raw
        path=self.writer.root/turn.NAME
        path.write_bytes(raw);path.chmod(0o600)
        with patch.object(turn,'_now',return_value=10**9*(turn.MAX_SECONDS+2)):
            with turn.Turn(self.writer) as next_turn:
                self.assertNotEqual(next_turn.raw,raw)
                next_turn.check()


if __name__=='__main__':unittest.main()
