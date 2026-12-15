#!/usr/bin/env python3
"""Notify Gotify about ARTEX task outcomes without starting or modifying tasks."""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

CONFIG = Path('/run/secrets/task-observer.json')
STATE = Path('/state/tasks.json')
HEARTBEAT = Path('/state/heartbeat')


def atomic_json(path, value):
    temporary = path.with_name(path.name + '.new')
    with temporary.open('w') as output:
        json.dump(value, output)
        output.flush()
        os.fsync(output.fileno())
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def task_state(task):
    return {'status': task['status'], 'completed_at': task.get('completed_at', '')}


def observe(tasks, state, send, save):
    """Seed historical outcomes, then commit each acknowledged transition."""
    if state is None:
        state = {str(task['id']): task_state(task) for task in tasks}
        save(state)
        return state
    for task in tasks:
        identifier = str(task['id'])
        current = task_state(task)
        if current == state.get(identifier):
            continue
        if current['status'] in {'done', 'failed'}:
            send(task)
        state[identifier] = current
        save(state)
    return state


def request_json(url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers=headers or {})
    if data is not None:
        request.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_tasks(config, token):
    base = config['artex_base_url'].rstrip('/')
    if token is None:
        credentials = {'username': config['artex_username'], 'password': config['artex_password']}
        token = request_json(base + '/api/auth/login', credentials)['token']
    try:
        result = request_json(base + '/api/tasks', headers={'Authorization': 'Bearer ' + token})
    except urllib.error.HTTPError as error:
        if error.code != 401:
            raise
        credentials = {'username': config['artex_username'], 'password': config['artex_password']}
        token = request_json(base + '/api/auth/login', credentials)['token']
        result = request_json(base + '/api/tasks', headers={'Authorization': 'Bearer ' + token})
    tasks = result['tasks']
    identifiers = [str(task['id']) for task in tasks]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError('Duplicate task identifiers')
    return tasks, token


def send_outcome(config, task):
    status = task['status']
    name = str(task.get('name') or 'Task ' + str(task['id']))[:160]
    message = '\n'.join([name, 'Status: ' + status, 'Task ID: ' + str(task['id']), config['public_base_url']])
    headers = {'X-Gotify-Key': config['gotify_token'], 'Host': config['gotify_host']}
    result = request_json(config['gotify_url'], {'title': 'ARTEX task ' + status, 'message': message, 'priority': 8 if status == 'failed' else 5}, headers)
    if not isinstance(result.get('id'), int):
        raise ValueError('Gotify acknowledgement missing')


def main():
    os.umask(0o077)
    token = None
    while True:
        interval = 60
        try:
            config = json.loads(CONFIG.read_text())
            interval = max(5, int(config.get('interval_seconds', 60)))
            state = json.loads(STATE.read_text()) if STATE.exists() else None
            if state is not None and not isinstance(state, dict):
                raise ValueError('Invalid observer state')
            tasks, token = fetch_tasks(config, token)
            observe(tasks, state, lambda task: send_outcome(config, task), lambda value: atomic_json(STATE, value))
            HEARTBEAT.write_text(str(int(time.time())))
            print('Task observation completed', flush=True)
        except Exception as error:
            # Log only the type. Credentials, request bodies and URLs stay private.
            print('Task observation failed: ' + type(error).__name__, flush=True)
        time.sleep(interval)


if __name__ == '__main__':
    main()
