import socket
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fireforge.simu.simulation import stop
from fireforgeserver.server import Server

pytestmark = pytest.mark.core


def test_explicit_server_port_cannot_be_shared():
    first = Server('127.0.0.1', 0, 'unused', False, '', False)
    try:
        first.socket.listen()
        port = first.socket.getsockname()[1]
        with pytest.raises(OSError):
            Server('127.0.0.1', port, 'unused', False, '', False)
    finally:
        first.socket.close()


@pytest.mark.parametrize('received_images, error', [(0, ''), (1, ''), (1, 'Traceback (most recent call last):\n')])
def test_simulation_requires_received_images_and_no_server_error(tmp_path, monkeypatch, received_images, error):
    from fireforge.simu import simulation

    output = tmp_path / 'output.h5'
    output.touch()  # A stale output must not turn an empty response into success.
    monkeypatch.setattr(simulation, 'prepare_inputs', lambda *args: ('module', tmp_path / 'input.h5', output))
    server = Mock(poll=Mock(return_value=None), log_thread=None)
    client = Mock(poll=Mock(return_value=0), returncode=0, log_thread=None)

    def open_server(port, *, log_path, **options):
        assert port == 0
        log_path.write_text('Serving on port 12345\n' + error)
        return server

    def open_client(*args, port, log_path, **options):
        assert port == 12345
        log_path.write_text(f'Sent 0 images | Received {received_images} images\nSession complete\n')
        return client

    monkeypatch.setattr(simulation, 'open_server', open_server)
    monkeypatch.setattr(simulation, 'open_client', open_client)
    result = simulation.run_simulation('module', 'input.h5', output)
    assert result['passed'] == bool(received_images and not error)


@pytest.mark.parametrize("after_client_starts", [False, True])
def test_cancellation_cleans_up_reconstruction_processes(tmp_path, monkeypatch, after_client_starts):
    from fireforge.simu import simulation

    cancel = threading.Event()
    if not after_client_starts:
        cancel.set()
    output = tmp_path / "output.h5"
    monkeypatch.setattr(simulation, "prepare_inputs", lambda *args: ("module", tmp_path / "input.h5", output))
    server, client = Mock(), Mock()
    for process in (server, client):
        process.poll.return_value = None
        process.log_thread = None
        process.returncode = 0

    def open_server(port, *, log_path, **options):
        log_path.write_text("Serving on port 12345\n")
        return server

    def open_client(*args, log_path, **options):
        log_path.write_text("Session complete\n")
        output.touch()
        cancel.set()
        return client

    monkeypatch.setattr(simulation, "open_server", open_server)
    monkeypatch.setattr(simulation, "open_client", open_client)
    result = simulation.run_simulation("module", "input.h5", output, cancel=cancel)
    assert not result["passed"]
    server.terminate.assert_called_once()
    assert client.terminate.call_count == int(after_client_starts)


def test_stop_waits_for_log_file_to_close_even_after_process_exits(tmp_path):
    opened = threading.Event()
    release = threading.Event()
    stopped = threading.Event()
    logfile = tmp_path / "server.log"

    def forward():
        with logfile.open("w") as stream:
            opened.set()
            release.wait(5)
            stream.write("last message\n")

    reader = threading.Thread(target=forward)
    reader.start()
    process = SimpleNamespace(poll=lambda: 0, log_thread=reader)

    def finish():
        stop(process)
        stopped.set()

    caller = threading.Thread(target=finish)
    try:
        assert opened.wait(5)
        caller.start()
        assert not stopped.wait(0.05)
        release.set()
        caller.join(5)
        assert stopped.is_set()
        assert logfile.read_text() == "last message\n"
        logfile.unlink()
    finally:
        release.set()
        reader.join(5)
        if caller.ident is not None:
            caller.join(5)


def test_busy_port_is_reported_before_the_server_starts():
    from fireforge.server.server import open_server

    with socket.socket() as busy:
        busy.bind(('0.0.0.0', 0))
        busy.listen()
        port = busy.getsockname()[1]
        with pytest.raises(ValueError, match=f'Cannot use port {port}'):
            open_server(port, background=True)
