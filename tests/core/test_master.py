import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import Mock

import pytest

from fireforge.ipc.client import FireForgeClient
from fireforge.ipc.master import MasterDaemon


pytestmark = pytest.mark.core


@pytest.fixture
def accounts(tmp_path):
    path = tmp_path / 'accounts.json'
    path.write_text(json.dumps({'users': {
        'bob': {'password': 'bob-test'},
        'alice': {'password': 'alice-test'},
        'disabled': {'password': 'test', 'enabled': False},
    }}), encoding='utf-8')
    return path


@pytest.fixture
def master(accounts, tmp_path):
    instance = MasterDaemon(accounts_path=accounts, user_root=tmp_path / 'users', port=0)
    results = []

    def run():
        try:
            results.append(instance.run())
        except Exception as error:
            results.append(error)

    thread = Thread(target=run)
    thread.start()
    try:
        deadline = monotonic() + 5
        while instance.port == 0 and thread.is_alive() and monotonic() < deadline:
            sleep(0.01)
        assert instance.port != 0
        yield instance
    finally:
        instance.stop()
        thread.join(10)
        assert not thread.is_alive()
        assert results == [0]


def test_default_start_does_not_initialize_environment(monkeypatch):
    from fireforge.init import start

    initialize = Mock()
    instance = Mock()
    instance.run.return_value = 0
    monkeypatch.setattr(start, 'init', initialize)
    monkeypatch.setattr(start, 'MasterDaemon', Mock(return_value=instance))
    assert start.start() == 0
    initialize.assert_not_called()


@pytest.mark.parametrize('uid,pwd', [
    ('bob', 'wrong'), ('unknown', 'test'), ('disabled', 'test'), ('bob', None),
])
def test_invalid_credentials_never_spawn(accounts, tmp_path, monkeypatch, uid, pwd):
    from fireforge.ipc import master as module

    spawn = Mock()
    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    instance = MasterDaemon(accounts_path=accounts, user_root=tmp_path / 'users')
    with pytest.raises(PermissionError):
        instance.start_daemon(uid, pwd)
    spawn.assert_not_called()
    assert not (tmp_path / 'users').exists()


def test_start_passes_identity_and_separate_environments(accounts, tmp_path, monkeypatch):
    from fireforge.ipc import master as module

    launches = []

    def spawn(command, *, env, **options):
        process = Mock()
        process.poll.return_value = None
        if os.name == 'nt':
            assert options == {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            assert options == {'start_new_session': True}
        launches.append((command, env, process))
        return process

    monkeypatch.setattr(module.subprocess, 'Popen', spawn)
    original_root = os.environ.get('FIREFORGE_USER_ROOT')
    instance = MasterDaemon(accounts_path=accounts, user_root=tmp_path / 'users')
    bob = instance.start_daemon('bob', 'bob-test')
    alice = instance.start_daemon('alice', 'alice-test')
    assert instance.start_daemon('bob', 'bob-test') == bob
    assert len(launches) == 2
    for uid, (command, env, _) in zip(('bob', 'alice'), launches):
        assert Path(env['FIREFORGE_USER_ROOT']) == (tmp_path / 'users' / uid).resolve()
        assert env['FIREFORGE_UID'] == uid
        assert env['FIREFORGE_MASTER_PORT'] == str(instance.port)
        assert 'FIREFORGE_READY_FILE' not in env
        assert '--pwd' not in command
    assert os.environ.get('FIREFORGE_USER_ROOT') == original_root
    assert bob['port'] > 0 and alice['port'] > 0


def test_user_directory_cannot_escape_root(accounts, tmp_path):
    data = {'users': {'../outside': {'password': 'test'}}}
    accounts.write_text(json.dumps(data), encoding='utf-8')
    instance = MasterDaemon(accounts_path=accounts, user_root=tmp_path / 'users')
    with pytest.raises(ValueError, match='escapes'):
        instance.start_daemon('../outside', 'test')


def test_spawn_failure_is_reported_and_not_registered(accounts, tmp_path, monkeypatch):
    from fireforge.ipc import master as module

    monkeypatch.setattr(module.subprocess, 'Popen', Mock(side_effect=OSError('launch failed')))
    instance = MasterDaemon(accounts_path=accounts, user_root=tmp_path / 'users')
    with pytest.raises(OSError, match='launch failed'):
        instance.start_daemon('bob', 'bob-test')
    assert instance.daemons == {}


def test_master_only_accepts_start_and_authenticate(master):
    control = FireForgeClient(port=master.port, response_timeout=5)
    assert control.request('master.authenticate', {'uid': 'bob', 'pwd': 'bob-test'}) is True
    with pytest.raises(RuntimeError, match='Invalid UID or password'):
        control.request('master.authenticate', {'uid': 'bob', 'pwd': 'wrong'})
    with pytest.raises(RuntimeError, match='Expected master.start or master.authenticate'):
        control.request('graph.read')
    assert master.daemons == {}


def test_disconnected_request_does_not_stop_master(master):
    with socket.create_connection(('127.0.0.1', master.port)):
        pass
    control = FireForgeClient(port=master.port, response_timeout=5)
    assert control.request('master.authenticate', {'uid': 'bob', 'pwd': 'bob-test'}) is True


def test_incomplete_connection_does_not_block_authentication(master):
    with socket.create_connection(('127.0.0.1', master.port)) as idle:
        idle.sendall(b'{"operation":')
        control = FireForgeClient(port=master.port, response_timeout=1)
        assert control.request('master.authenticate', {'uid': 'bob', 'pwd': 'bob-test'}) is True


def test_concurrent_logins_launch_once_without_blocking_authentication(master, monkeypatch):
    from fireforge.ipc import master as module

    launching = Event()
    release = Event()
    process = Mock(pid=1234)
    process.poll.return_value = None

    def spawn(*args, **kwargs):
        launching.set()
        assert release.wait(5)
        return process

    popen = Mock(side_effect=spawn)
    monkeypatch.setattr(module.subprocess, 'Popen', popen)
    control = FireForgeClient(port=master.port, response_timeout=5)
    with ThreadPoolExecutor(max_workers=3) as requests:
        starts = [requests.submit(control.request, 'master.start', {'uid': 'bob', 'pwd': 'bob-test'})
                  for _ in range(3)]
        try:
            assert launching.wait(5)
            auth = FireForgeClient(port=master.port, response_timeout=1)
            assert auth.request('master.authenticate', {'uid': 'alice', 'pwd': 'alice-test'}) is True
        finally:
            release.set()
        endpoints = [start.result(timeout=5) for start in starts]
    assert endpoints[0] == endpoints[1] == endpoints[2]
    popen.assert_called_once()


def test_login_and_per_syscall_authentication_with_real_workers(master, accounts, tmp_path):
    bob = FireForgeClient(master_port=master.port, response_timeout=10)
    alice = FireForgeClient(master_port=master.port, response_timeout=10)
    bob.login('bob', 'bob-test')
    alice.login('alice', 'alice-test')
    assert bob.port != alice.port

    process = master.daemons['bob']['process']
    bob.login('bob', 'bob-test')
    assert master.daemons['bob']['process'] is process

    bob.request('project.new', {'name': 'bob-project'})
    bob.request('project.save')
    assert [entry['name'] for entry in bob.request('file.list', {'root': 'graphs'})] == ['bob-project.ffg']
    assert alice.request('file.list', {'root': 'graphs'}) == []

    # Alice's valid credentials cannot authorize a syscall on Bob's daemon.
    wrong_user = FireForgeClient(port=bob.port, response_timeout=5)
    wrong_user.credentials = {'uid': 'alice', 'pwd': 'alice-test'}
    with pytest.raises(RuntimeError, match='UID does not own'):
        wrong_user.request('project.new', {'name': 'rejected'})

    # Unchanged clients do not get an authentication bypass.
    with pytest.raises(RuntimeError, match='UID does not own'):
        FireForgeClient(port=bob.port).request('graph.read')

    data = json.loads(accounts.read_text(encoding='utf-8'))
    data['users']['bob']['password'] = 'changed'
    accounts.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(RuntimeError, match='Invalid UID or password'):
        bob.request('project.new', {'name': 'rejected'})
    bob.login('bob', 'changed')
    assert [entry['name'] for entry in bob.request('file.list', {'root': 'graphs'})] == ['bob-project.ffg']
    with pytest.raises(RuntimeError, match='FileNotFoundError'):
        bob.request('project.open', {'root': 'graphs', 'path': 'missing.ffg'})

    log = (master.user_root / 'bob' / 'logs' / 'daemon.log').read_text(encoding='utf-8')
    assert 'Inspect environment' in log
    assert 'FireForgeDaemon ready (uid=bob)' in log
    assert 'project.save | duration=' in log
    assert 'FileNotFoundError' in log
    assert 'UID does not own this daemon' in log
    assert 'bob-test' not in log
    assert 'alice-test' not in log
    assert '\x1b[' not in log

    bob.request('daemon.stop')
    process.wait(timeout=10)
    bob.login('bob', 'changed')
    restarted_log = (master.user_root / 'bob' / 'logs' / 'daemon.log').read_text(encoding='utf-8')
    assert restarted_log.startswith(log)
    assert restarted_log.count('FireForgeDaemon Started (uid=bob)') == 2

    # A stopped master prevents further dispatch on its managed daemon.
    processes = [daemon['process'] for daemon in master.daemons.values()]
    master.stop()
    for child in processes:
        child.wait(timeout=10)
    assert all(child.poll() is not None for child in processes)


def test_run_reports_bind_failure():
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        reservation.listen()
        instance = MasterDaemon(port=reservation.getsockname()[1])
        with pytest.raises(OSError):
            instance.run()


def test_idle_master_handles_keyboard_interrupt(tmp_path):
    script = """
import sys
from _thread import interrupt_main
from threading import Timer
from fireforge.ipc.master import MasterDaemon

timer = Timer(0.2, interrupt_main)
timer.start()
assert MasterDaemon(sys.argv[1], port=0).run() == 0
timer.join()
"""
    subprocess.run([sys.executable, '-c', script, str(tmp_path / 'accounts.json')], check=True, timeout=10,
                   capture_output=True, text=True)


def test_first_start_creates_the_builtin_account_and_keeps_an_existing_file(tmp_path):
    path = tmp_path / 'accounts.json'
    instance = MasterDaemon(path, tmp_path / 'users')
    instance.create_accounts()
    assert instance.authenticate('master', 'master') is True
    if os.name != 'nt':
        assert path.stat().st_mode & 0o077 == 0
    path.write_text(json.dumps({'users': {'alice': {'password': 'secret'}}}), encoding='utf-8')
    instance.create_accounts()
    assert instance.authenticate('alice', 'secret') is True
    with pytest.raises(PermissionError):
        instance.authenticate('master', 'master')
