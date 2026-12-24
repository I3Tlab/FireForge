import socket
import threading
from unittest.mock import MagicMock, Mock

import pytest

from fireforge import constants
from fireforge.ipc import client, daemon

pytestmark = pytest.mark.core


@pytest.mark.parametrize('args,code', [(['--help'], 0), (['status'], 2), (['--verbose'], 2)])
def test_master_entrypoint_handles_arguments(monkeypatch, args, code):
    import fireforge.__main__ as entrypoint

    start = Mock(return_value=7)
    monkeypatch.setattr(entrypoint, 'start', start)
    with pytest.raises(SystemExit) as caught:
        entrypoint.main(args)
    assert caught.value.code == code
    start.assert_not_called()
    assert entrypoint.main([]) == 7
    start.assert_called_once_with()


@pytest.fixture
def environment(monkeypatch):
    from fireforge.init import start as initialization

    monkeypatch.setattr(initialization, "init", Mock())
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    monkeypatch.setattr(constants, "IPC_PORT", port)
    ready = threading.Event()
    original_run = daemon.FireForgeDaemon.run

    def run(server):
        # Startup output must finish before pytest switches capture phases.
        ready.set()
        return original_run(server)

    monkeypatch.setattr(daemon.FireForgeDaemon, "run", run)
    results = []
    thread = threading.Thread(target=lambda: results.append(initialization.start_daemon(
        host=constants.IPC_HOST, port=port)), daemon=True)
    thread.start()
    assert ready.wait(5)
    connection = client.FireForgeClient(host=constants.IPC_HOST, port=port)
    yield connection
    if thread.is_alive():
        connection.request("daemon.stop")
    thread.join(5)
    assert not thread.is_alive()


def test_environment_start_and_stop(environment):
    assert environment.request("daemon.stop") == 0


def test_reconstruction_can_be_cancelled_over_another_connection(environment, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from fireforge.api.handlers import execution

    started = threading.Event()
    def run(module, infile, outfile, *, cancel, on_output, **options):
        on_output("server", "reconstruction started\n")
        started.set()
        assert cancel.wait(5), "Cancellation request did not reach the active run"
        return {"passed": False, "output": Path(outfile), "server_log": "cancelled", "client_log": ""}

    monkeypatch.setattr(execution, "run_simulation", run)
    connection = client.FireForgeClient(host=constants.IPC_HOST, port=constants.IPC_PORT)
    output = []
    assert connection.request("reconstruction.cancel") == {"cancelled": False}
    with ThreadPoolExecutor(max_workers=1) as requests:
        future = requests.submit(connection.request, "reconstruction.run",
                                 {"module": "example", "infile": "input.h5", "outfile": "result.h5",
                                  "verbose": True}, output.append)
        try:
            assert started.wait(5)
            assert connection.request("reconstruction.cancel") == {"cancelled": True}
            assert not future.result(timeout=5)["passed"]
        finally:
            execution.cancel_reconstruction()
    assert "reconstruction started" in "".join(output)
    assert connection.request("reconstruction.cancel") == {"cancelled": False}
    assert environment.request("daemon.status") == 0


def test_other_requests_run_during_a_reconstruction(environment, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from fireforge.api.handlers import execution

    started = threading.Semaphore(0)
    release = threading.Event()

    def run(module, infile, outfile, *, on_output, **options):
        started.release()
        assert release.wait(10)
        on_output("server", f"{infile} done\n")
        return {"passed": True, "output": Path(outfile), "server_log": "", "client_log": ""}

    monkeypatch.setattr(execution, "run_simulation", run)
    connection = client.FireForgeClient(host=constants.IPC_HOST, port=constants.IPC_PORT, response_timeout=3)
    outputs = {"first": [], "second": [], "other": []}
    with ThreadPoolExecutor(max_workers=2) as requests:
        runs = [requests.submit(environment.request, "reconstruction.run",
                                {"module": "example", "infile": f"{name}.h5", "verbose": True}, outputs[name].append)
                for name in ("first", "second")]
        try:
            assert started.acquire(timeout=5)
            connection.request("project.new", {"name": "free"}, outputs["other"].append)
            assert connection.request("graph.read")["name"] == "free"
            assert not started.acquire(timeout=0.2)
            assert not any(run.done() for run in runs)
        finally:
            release.set()
        assert all(run.result(timeout=5)["passed"] for run in runs)
    assert "first.h5 done" in "".join(outputs["first"])
    assert "second.h5 done" in "".join(outputs["second"])
    assert "done" not in "".join(outputs["other"])


def test_duplicate_start_keeps_environment_running(environment, monkeypatch):
    from fireforge.ipc import check

    # The daemon redirects process-wide stdout while handling the port probe.
    warning = Mock()
    monkeypatch.setattr(check, "stdoutlogger", warning)

    with pytest.raises(RuntimeError, match="already in use"):
        check.check_session()
    assert "already in use" in warning.call_args.args[0]
    # Wait for the daemon to finish the probe and restore process-wide stdout.
    assert environment.request("daemon.status") == 0
    assert environment.request("daemon.status") == 0


def test_status_keeps_daemon_available(environment):
    assert environment.request("daemon.status") == 0
    assert environment.request("daemon.status") == 0


def test_syscall_output_streams_and_preserves_arguments(monkeypatch):
    import json

    messages = []
    connection = MagicMock()
    connection.makefile.return_value.__enter__.return_value.readline.return_value = (
        json.dumps({'operation': 'project.open', 'arguments': {'name': 'name with spaces'}}) + "\n"
    )
    monkeypatch.setattr(daemon, "send", lambda connection, **message: messages.append(message))

    def dispatch(operation, arguments):
        assert operation == 'project.open'
        assert arguments == {'name': 'name with spaces'}
        print("hello", end="")
        print(" from syscall", end="")
        assert messages == [{"output": "hello"}, {"output": " from syscall"}]
        return {'name': 'name with spaces'}

    monkeypatch.setattr(daemon, 'dispatch', dispatch)
    instance = daemon.FireForgeDaemon(None)
    assert instance.handle(connection) is True
    assert messages[-1] == {"result": {'name': 'name with spaces'}}
    log = instance.logger.path.read_text(encoding='utf-8')
    assert 'hello from syscall' in log
    assert 'project.open | duration=' in log


def test_incomplete_request_times_out_and_daemon_continues(environment, monkeypatch):
    original = daemon.FireForgeDaemon.handle

    def handle(server, connection):
        server.request_timeout = 0.05
        return original(server, connection)

    monkeypatch.setattr(daemon.FireForgeDaemon, "handle", handle)
    with socket.create_connection((constants.IPC_HOST, constants.IPC_PORT), timeout=2) as connection:
        connection.sendall(b'["help"]')
        with connection.makefile('r', encoding='utf-8') as response:
            import json
            messages = [json.loads(line) for line in response]
        assert messages[-1]["error"]["type"] == "TimeoutError"
    assert environment.request("daemon.status") == 0


@pytest.mark.parametrize("response_timeout", [None, 12.0])
def test_client_uses_separate_timeouts(monkeypatch, response_timeout):
    connection = MagicMock()
    connection.makefile.return_value.__enter__.return_value.__iter__.return_value = iter([
        '{"output": "working"}\n', '{"result": 7}\n',
    ])
    connect = MagicMock()
    connect.return_value.__enter__.return_value = connection
    monkeypatch.setattr(socket, "create_connection", connect)
    configured = client.FireForgeClient(connect_timeout=2.0, response_timeout=response_timeout)
    assert configured.request("modules.list") == 7
    connect.assert_called_once_with((configured.host, configured.port), timeout=2.0)
    connection.settimeout.assert_called_once_with(response_timeout)


def test_status_uses_client_timeout(monkeypatch, capsys):
    connection = MagicMock()
    connection.makefile.return_value.__enter__.return_value.__iter__.side_effect = socket.timeout("timed out")
    connect = MagicMock()
    connect.return_value.__enter__.return_value = connection
    monkeypatch.setattr(socket, "create_connection", connect)

    with pytest.raises(socket.timeout):
        client.FireForgeClient(response_timeout=2.0).request("daemon.status")
    connection.settimeout.assert_called_once_with(2.0)


def test_request_timeout_cleared_before_syscall(monkeypatch):
    connection = MagicMock()
    connection.makefile.return_value.__enter__.return_value.readline.return_value = '{"operation":"graph.read"}\n'

    def dispatch(operation, arguments):
        connection.settimeout.assert_called_with(None)
        assert operation == 'graph.read'
        assert arguments == {}
        return {'nodes': {}}

    send = Mock()
    monkeypatch.setattr(daemon, "send", send)
    monkeypatch.setattr(daemon, "dispatch", dispatch)
    daemon.FireForgeDaemon(None).handle(connection)
    assert connection.settimeout.call_args_list[0].args == (5.0,)
    send.assert_called_once_with(connection, result={'nodes': {}})


def test_syscall_wire_errors_and_output_keep_existing_daemon_available(environment):
    import json
    from fireforge.api.registry import registered_syscalls

    def output_call():
        print('activity')
        return {'ok': True}

    registered_syscalls['test.output'] = output_call
    try:
        with socket.create_connection((constants.IPC_HOST, constants.IPC_PORT)) as connection:
            connection.sendall(b'{"operation":"test.output","arguments":{}}\n')
            with connection.makefile('r', encoding='utf-8') as reader:
                messages = [json.loads(line) for line in reader]
        assert ''.join(message.get('output', '') for message in messages) == 'activity\n'
        assert messages[-1] == {'result': {'ok': True}}
        with socket.create_connection((constants.IPC_HOST, constants.IPC_PORT)) as connection:
            connection.sendall(b'{"operation":42,"arguments":{}}\n')
            with connection.makefile('r', encoding='utf-8') as reader:
                message = json.loads(reader.readline())
        assert message['error']['type'] == 'ValueError'
        assert environment.request('daemon.status') == 0
    finally:
        registered_syscalls.pop('test.output')


def test_reconstruction_syscall_runs_real_server_and_client(environment, ff, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path
    from fireforge.filesystem.managers.modules.module_manager import ModuleManager
    from fireforge.server.log_utils import start_log_forwarder
    from fireforge.simu import simulation

    monkeypatch.setattr(simulation, 'module_manager', ModuleManager(constants.OUTPUT_DIR))
    watchdogs = []

    def open_server(port, *, background, log_path):
        code = ("import fireforge; from fireforge import constants; "
                f"fireforge.__path__.append({constants.OUTPUT_DIR!r}); "
                f"constants.DEBUG_DIR = {constants.DEBUG_DIR!r}; "
                "from fireforgeserver.main import cli; cli()")
        process = subprocess.Popen([sys.executable, '-u', '-c', code, '-v', '--host', '127.0.0.1',
                                    '--port', str(port), '-d', 'null'], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, bufsize=1)
        process.log_thread = start_log_forwarder(process, log_path)
        watchdog = threading.Timer(20, lambda: process.terminate() if process.poll() is None else None)
        watchdog.daemon = True
        watchdog.start()
        watchdogs.append(watchdog)
        return process

    monkeypatch.setattr(simulation, 'open_server', open_server)
    configured = client.FireForgeClient(host=constants.IPC_HOST, port=constants.IPC_PORT)
    configured.request('project.new', {'name': 'recon_syscall'})
    for nid, kind in [('source','input_recon'), ('ifft','ifft2c'), ('rss','rss'), ('sink','output_img')]:
        configured.request('graph.node.add', dict(node_id=nid, node_type=kind))
    for source, output, target, input in [('source','kspace','ifft','kspace'),
                                         ('ifft','coil_img','rss','coil_img'), ('rss','img','sink','img')]:
        configured.request('graph.connection.add', dict(source=source, output=output, target=target, input=input))
    configured.request('project.compile')
    configured.request('data.phantom.generate', dict(name='raw.h5', matrix_size=16, coils=2, oversampling=1,
                                                    acs_lines=16, noise_scans=0, phasecorr_readouts=0,
                                                    navigator_readouts=0, noise_level=0))
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    try:
        result = configured.request('reconstruction.run', dict(module='recon_syscall.py', infile='raw.h5',
                                                               outfile='result.h5', port=port))
    finally:
        for watchdog in watchdogs:
            watchdog.cancel()
            watchdog.join(1)
    assert result['passed'], result['server_log'] + result['client_log']
    assert Path(result['output']).is_file()
    assert configured.request('data.metrics', dict(reference='result.h5', target='result.h5'))['SSIM'] == 1.0


@pytest.mark.parametrize("shutdown", ["stop", "event"])
def test_daemon_shutdown_waits_for_reconstruction_without_cancelling(ff, monkeypatch, shutdown):
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from fireforge.api.handlers import execution

    ready = threading.Event()
    started = threading.Event()
    release = threading.Event()
    stopping = threading.Event()
    shutdown_entered = threading.Event()
    address = []
    cancellation = []
    daemon_results = []

    def run(module, infile, outfile, *, cancel, **options):
        cancellation.append(cancel)
        started.set()
        assert release.wait(5)
        return {"passed": not cancel.is_set(), "output": Path(outfile),
                "server_log": "finished", "client_log": ""}

    def on_ready(host, port):
        address.extend((host, port))
        ready.set()

    handle = daemon.FireForgeDaemon.handle
    def handle_request(server, connection):
        if started.is_set():
            shutdown_entered.set()
        return handle(server, connection)

    accept = daemon.FireForgeDaemon.accept_requests
    def accept_requests(server, *args):
        try:
            return accept(server, *args)
        finally:
            if shutdown == "event":
                shutdown_entered.set()

    monkeypatch.setattr(execution, "run_simulation", run)
    monkeypatch.setattr(daemon.FireForgeDaemon, "handle", handle_request)
    monkeypatch.setattr(daemon.FireForgeDaemon, "accept_requests", accept_requests)
    server = threading.Thread(target=lambda: daemon_results.append(daemon.init_daemon(
        host="127.0.0.1", port=0, on_ready=on_ready, stop_event=stopping)), daemon=True)
    server.start()
    try:
        assert ready.wait(5)
        connection = client.FireForgeClient(host=address[0], port=address[1], response_timeout=5)
        with ThreadPoolExecutor(max_workers=2) as requests:
            reconstruction = requests.submit(connection.request, "reconstruction.run",
                                            {"module": "example", "infile": "input.h5"})
            try:
                assert started.wait(5)
                if shutdown == "event":
                    stopping.set()
                else:
                    command = requests.submit(connection.request, "daemon." + shutdown)
                assert shutdown_entered.wait(5)
                assert not cancellation[0].wait(0.2)
                assert server.is_alive()
                assert not reconstruction.done()
                release.set()
                assert reconstruction.result(timeout=5)["passed"]
                if shutdown != "event":
                    assert command.result(timeout=5) == 0
            finally:
                release.set()
    finally:
        release.set()
        stopping.set()
        server.join(5)
    assert not server.is_alive()
    assert daemon_results == [0]
