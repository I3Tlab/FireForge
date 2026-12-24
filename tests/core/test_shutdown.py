import json
import os
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fireforge.ipc import master


pytestmark = pytest.mark.core


def test_graceful_shutdown_waits_without_forcing_process_tree(monkeypatch):
    process = Mock()
    process.poll.return_value = None
    force = Mock()
    monkeypatch.setattr(master.subprocess, 'run', force)
    master.terminate_process(process)
    expected = signal.CTRL_BREAK_EVENT if os.name == 'nt' else signal.SIGTERM
    process.send_signal.assert_called_once_with(expected)
    process.wait.assert_called_once_with(timeout=10)
    force.assert_not_called()


@pytest.mark.parametrize('platform', ['nt', 'posix'])
def test_shutdown_timeout_forces_the_process_group(monkeypatch, platform):
    process = Mock(pid=1234)
    process.poll.return_value = None
    process.wait.side_effect = [subprocess.TimeoutExpired('worker', 0.1), 0]
    kill_group = Mock()
    monkeypatch.setattr(master, 'os', SimpleNamespace(name=platform, killpg=kill_group))
    monkeypatch.setattr(master, 'signal', SimpleNamespace(CTRL_BREAK_EVENT=1, SIGTERM=15, SIGKILL=9))
    force = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(master.subprocess, 'run', force)
    master.terminate_process(process, timeout=0.1)
    if platform == 'nt':
        force.assert_called_once_with(['taskkill', '/PID', '1234', '/T', '/F'],
                                      capture_output=True, text=True, timeout=5)
    else:
        kill_group.assert_called_once_with(1234, 9)
    assert process.wait.call_count == 2


def test_forced_shutdown_closes_a_real_descendant_listener(tmp_path):
    marker = tmp_path / 'listener.json'
    child_script = """
import json, os, signal, socket, sys, time
from pathlib import Path
signal.signal(signal.SIGBREAK if os.name == 'nt' else signal.SIGTERM, signal.SIG_IGN)
with socket.socket() as server:
    server.bind(('127.0.0.1', 0))
    server.listen()
    Path(sys.argv[1]).write_text(json.dumps({'pid': os.getpid(), 'port': server.getsockname()[1]}))
    time.sleep(120)
"""
    parent_script = f"""
import os, signal, subprocess, sys, time
signal.signal(signal.SIGBREAK if os.name == 'nt' else signal.SIGTERM, signal.SIG_IGN)
subprocess.Popen([sys.executable, '-c', {child_script!r}, sys.argv[1]])
time.sleep(120)
"""
    options = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
               else {'start_new_session': True})
    process = subprocess.Popen([sys.executable, '-c', parent_script, str(marker)], **options)
    child = None
    try:
        deadline = monotonic() + 10
        while not marker.exists() and monotonic() < deadline:
            sleep(0.02)
        child = json.loads(marker.read_text())
        master.terminate_process(process, timeout=0.2)
        assert process.poll() is not None
        # Only the parent is waited for; the killed child can hold its port a moment longer.
        deadline = monotonic() + 5
        while True:
            with socket.socket() as connection:
                connection.settimeout(1)
                if connection.connect_ex(('127.0.0.1', child['port'])) != 0:
                    break
            assert monotonic() < deadline, 'The child process is still listening'
            sleep(0.02)
    finally:
        if process.poll() is None:
            master.terminate_process(process, timeout=0)
        if child is not None:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(child['pid']), '/T', '/F'],
                               capture_output=True, timeout=5)
            else:
                try:
                    os.kill(child['pid'], signal.SIGKILL)
                except ProcessLookupError:
                    pass


def test_worker_interrupt_cancels_reconstruction_and_reaps_children(tmp_path):
    # Exercise the worker's signal handler without requiring a visible Windows console.
    script = """
import os, signal, subprocess, sys, threading, time
from _thread import interrupt_main
from pathlib import Path
from fireforge import constants
from fireforge.api.handlers import execution
from fireforge.ipc import worker
from fireforge.ipc.client import FireForgeClient
from fireforge.server import server
from fireforge.simu import simulation

root = Path(constants.USR)
children = []
results = []
threads = []
shutdown_signal = signal.SIGBREAK if os.name == 'nt' else signal.SIGTERM
child_script = '''
import os, signal, sys, time
from pathlib import Path
if os.name == 'nt':
    signal.signal(signal.SIGBREAK, signal.SIG_IGN)
Path(sys.argv[1]).touch()
time.sleep(120)
'''

def launch():
    ready = root / ('child-' + str(len(children)))
    process = subprocess.Popen([sys.executable, '-c', child_script, str(ready)])
    children.append(process)
    deadline = time.monotonic() + 5
    while not ready.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert ready.exists()
    return process

def open_server(port, *, log_path, **options):
    process = launch()
    log_path.write_text('Serving on port 12345\\n')
    return process

def open_client(*args, **options):
    return launch()

simulation.prepare_inputs = lambda *args: ('test', root / 'input.h5', root / 'output.h5')
simulation.open_server = open_server
simulation.open_client = open_client
server.open_server = lambda *args, **kwargs: launch()
original_start = worker.start_daemon

def run(**options):
    original_ready = options['on_ready']
    def on_ready(host, port):
        original_ready(host, port)
        execution.start_server(9002)
        def reconstruct():
            client = FireForgeClient(host=host, port=port)
            results.append(client.request('reconstruction.run',
                {'module': 'test', 'infile': 'input.h5'}))
        def interrupt():
            deadline = time.monotonic() + 8
            while (len(children) < 3 or not (root / 'child-2').exists()) and time.monotonic() < deadline:
                time.sleep(0.01)
            interrupt_main(shutdown_signal)
        for function in (reconstruct, interrupt):
            thread = threading.Thread(target=function)
            threads.append(thread)
            thread.start()
    options['on_ready'] = on_ready
    return original_start(**options)

worker.start_daemon = run
try:
    assert worker.main(['--port', '0']) == 130
    for thread in threads:
        thread.join(5)
        assert not thread.is_alive()
    assert len(children) == 3
    assert results and results[0]['passed'] is False
    assert all(child.poll() is not None for child in children)
finally:
    for child in children:
        if child.poll() is None:
            child.kill()
        child.wait()
"""
    env = os.environ.copy()
    env['FIREFORGE_USER_ROOT'] = str(tmp_path / 'user')
    env.pop('FIREFORGE_UID', None)
    options = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
               else {'start_new_session': True})
    process = subprocess.Popen([sys.executable, '-c', script], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, **options)
    try:
        output, _ = process.communicate(timeout=25)
        assert process.returncode == 0, output
    finally:
        if process.poll() is None:
            master.terminate_process(process, timeout=0)
