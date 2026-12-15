import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('observer', Path(__file__).with_name('task-observer.py'))
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


class TaskObservationTests(unittest.TestCase):
    def test_initial_inventory_is_silent(self):
        sent = []
        saved = []
        state = observer.observe([{'id': '1', 'status': 'done'}], None, sent.append, saved.append)
        self.assertEqual(sent, [])
        self.assertEqual(state['1']['status'], 'done')
        self.assertEqual(len(saved), 1)

    def test_completion_is_delivered_once(self):
        sent = []
        state = {'1': {'status': 'running', 'completed_at': ''}}
        tasks = [{'id': '1', 'status': 'done', 'completed_at': 'first'}]
        observer.observe(tasks, state, sent.append, lambda value: None)
        observer.observe(tasks, state, sent.append, lambda value: None)
        self.assertEqual(len(sent), 1)

    def test_failed_delivery_preserves_prior_transition(self):
        state = {'1': {'status': 'running', 'completed_at': ''}}
        def fail(task):
            raise OSError('Unreachable test receiver')
        with self.assertRaises(OSError):
            observer.observe([{'id': '1', 'status': 'failed'}], state, fail, lambda value: None)
        self.assertEqual(state['1']['status'], 'running')

    def test_fast_new_task_is_reported_after_initial_seed(self):
        sent = []
        observer.observe([{'id': '2', 'status': 'done'}], {}, sent.append, lambda value: None)
        self.assertEqual(len(sent), 1)

    def test_new_completion_timestamp_reports_a_second_run(self):
        sent = []
        state = {'1': {'status': 'done', 'completed_at': 'first'}}
        observer.observe([{'id': '1', 'status': 'done', 'completed_at': 'second'}], state, sent.append, lambda value: None)
        self.assertEqual(len(sent), 1)

    def test_prior_acknowledgement_survives_later_failure(self):
        saved = []
        state = {}
        def send(task):
            if task['id'] == '2':
                raise OSError('Unreachable test receiver')
        with self.assertRaises(OSError):
            observer.observe([{'id': '1', 'status': 'done'}, {'id': '2', 'status': 'failed'}], state, send, lambda value: saved.append(dict(value)))
        self.assertIn('1', saved[-1])
        self.assertNotIn('2', saved[-1])


if __name__ == '__main__':
    unittest.main()
