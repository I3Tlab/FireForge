import socket
import sys
import threading
import types

import ismrmrd.xsd
import numpy as np
import pytest

from fireforgeserver.connection import Connection
from fireforgeserver.server import Server


pytestmark = pytest.mark.integration


@pytest.fixture
def live_server(tmp_path):
    server = Server("127.0.0.1", 0, "null", False, str(tmp_path), False)
    server.socket.listen(1)
    address = server.socket.getsockname()
    stopping = threading.Event()
    errors = []
    clients = []

    def serve():
        try:
            server.serve()
        except OSError as error:
            if not stopping.is_set():
                errors.append(error)

    def connect():
        sock = socket.create_connection(address, timeout=3)
        # MSG_WAITALL requires blocking sockets on Windows, as used by the client.
        sock.settimeout(None)
        client = Connection(sock, False)
        clients.append(client)
        return client

    def close_clients():
        for client in clients:
            client.shutdown_close()

    thread = threading.Thread(target=serve, daemon=True)
    watchdog = threading.Timer(10, close_clients)
    watchdog.daemon = True
    thread.start()
    watchdog.start()
    try:
        yield connect
    finally:
        stopping.set()
        watchdog.cancel()
        close_clients()
        try:
            server.socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        server.socket.close()
        thread.join(timeout=3)
        watchdog.join(timeout=1)
        assert not thread.is_alive(), "Server thread did not stop"
        assert not errors


@pytest.fixture
def metadata_xml(mrd_header):
    header = mrd_header()
    header.acquisitionSystemInformation = ismrmrd.xsd.acquisitionSystemInformationType(
        systemVendor="FireForge", systemModel="test", systemFieldStrength_T=3.0,
    )
    return ismrmrd.xsd.ToXML(header)


@pytest.mark.parametrize("trajectory_dimensions", [0, 2])
def test_server_sends_and_receives_acquisitions(
        live_server, acquisition, metadata_xml, complex_array, monkeypatch, trajectory_dimensions):
    module = types.ModuleType("_ff_test_server_echo")

    def process(connection, config, header):
        assert isinstance(header, ismrmrd.xsd.ismrmrdHeader)
        for item in connection:
            if item is None:
                break
            connection.send_acquisition(item)
        connection.send_close()

    module.process = process
    monkeypatch.setitem(sys.modules, module.__name__, module)
    client = live_server()
    client.send_config_text(module.__name__)
    client.send_metadata(metadata_xml)

    for index in range(3):
        sent = acquisition(y=index, z=1)
        sent.resize(number_of_samples=8, active_channels=2, trajectory_dimensions=trajectory_dimensions)
        sent.data[:] = complex_array(sent.data.shape)
        sent.traj[:] = np.arange(sent.traj.size, dtype=np.float32).reshape(sent.traj.shape)
        client.send_acquisition(sent)
        received = next(client)
        assert isinstance(received, ismrmrd.Acquisition)
        assert bytes(received.getHead()) == bytes(sent.getHead())
        np.testing.assert_array_equal(received.data, sent.data)
        np.testing.assert_array_equal(received.traj, sent.traj)

    client.send_close()
    assert next(client) is None
    assert client.is_exhausted
    assert client.sentAcqs == client.recvAcqs == 3


def test_server_accepts_another_measurement(live_server, metadata_xml):
    for _ in range(2):
        client = live_server()
        client.send_config_file("null")
        client.send_metadata(metadata_xml)
        client.send_close()
        assert next(client) is None
        assert client.is_exhausted
        client.shutdown_close()
