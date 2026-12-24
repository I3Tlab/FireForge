import io
import json
import socket
from threading import Thread
from time import sleep
from unittest.mock import MagicMock, Mock

import pytest

from fireforge.ipc.client import FireForgeClient


pytestmark = pytest.mark.core


def connection_with_response(monkeypatch, message):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.makefile.return_value.__enter__.return_value = io.StringIO(json.dumps(message) + '\n')
    connect = Mock(return_value=connection)
    monkeypatch.setattr('fireforge.ipc.client.socket.create_connection', connect)
    return connect, connection


def test_login_obtains_endpoint_then_checks_daemon(monkeypatch):
    calls = []

    def request(client, operation, arguments=None, on_output=None):
        calls.append((client.port, operation, arguments, client.credentials))
        if operation == 'master.start':
            return {'host': '127.0.0.1', 'port': 45001}
        assert operation == 'daemon.status'
        return 0

    monkeypatch.setattr(FireForgeClient, 'request', request)
    client = FireForgeClient(master_port=4321)
    client.login('bob', 'test')
    assert client.port == 45001
    assert client.credentials == {'uid': 'bob', 'pwd': 'test'}
    assert calls == [
        (4321, 'master.start', {'uid': 'bob', 'pwd': 'test'}, None),
        (45001, 'daemon.status', None, {'uid': 'bob', 'pwd': 'test'}),
    ]


def test_authenticated_request_goes_directly_to_user_daemon(monkeypatch):
    connect, connection = connection_with_response(monkeypatch, {'result': []})
    client = FireForgeClient(host='example.test', port=45001, master_port=4321)
    client.credentials = {'uid': 'bob', 'pwd': 'test'}
    arguments = {'root': 'graphs'}
    assert client.request('file.list', arguments) == []
    connect.assert_called_once_with(('example.test', 45001), timeout=5.0)
    assert json.loads(connection.sendall.call_args.args[0]) == {
        'operation': 'file.list', 'arguments': {'root': 'graphs'}, 'uid': 'bob', 'pwd': 'test',
    }
    assert arguments == {'root': 'graphs'}


def test_failed_login_cannot_fall_back_to_old_endpoint(monkeypatch):
    connect, _ = connection_with_response(monkeypatch, {
        'error': {'type': 'PermissionError', 'message': 'Invalid UID or password.'},
    })
    client = FireForgeClient(port=1234, master_port=4321)
    with pytest.raises(RuntimeError, match='Invalid UID or password'):
        client.login('bob', 'wrong')
    with pytest.raises(ConnectionError, match='Login has not completed'):
        client.request('file.list', {'root': 'graphs'})
    connect.assert_called_once_with(('127.0.0.1', 4321), timeout=5.0)


def test_direct_requests_keep_existing_wire_format(monkeypatch):
    connect, connection = connection_with_response(monkeypatch, {'result': []})
    client = FireForgeClient(port=1234)
    assert client.request('file.list', {'root': 'graphs'}) == []
    connect.assert_called_once_with(('127.0.0.1', 1234), timeout=5.0)
    assert json.loads(connection.sendall.call_args.args[0]) == {
        'operation': 'file.list', 'arguments': {'root': 'graphs'},
    }


def test_login_timeout_does_not_retry_a_syscall(monkeypatch):
    operations = []

    def request(client, operation, arguments=None, on_output=None):
        operations.append(operation)
        if operation == 'master.start':
            return {'host': '127.0.0.1', 'port': 45001}
        raise ConnectionRefusedError()

    monkeypatch.setattr(FireForgeClient, 'request', request)
    client = FireForgeClient()
    with pytest.raises(TimeoutError, match='login timed out'):
        client.login('bob', 'test', timeout=0)
    assert client.port is None
    assert operations == ['master.start']


def test_daemon_authenticates_before_dispatch_and_fails_closed(monkeypatch):
    from fireforge.ipc import daemon

    dispatch = Mock(return_value=0)
    authenticate = Mock()
    master = Mock()
    master.request = authenticate
    monkeypatch.setattr(daemon, 'dispatch', dispatch)
    monkeypatch.setattr(daemon, 'FireForgeClient', Mock(return_value=master))
    connection = Mock()
    instance = daemon.FireForgeDaemon(None, uid='bob', master_port=4321)
    request = {'uid': 'bob', 'pwd': 'test', 'operation': 'graph.read', 'arguments': {}}
    instance.handle_syscall(connection, request)
    authenticate.assert_called_once_with('master.authenticate', {'uid': 'bob', 'pwd': 'test'})
    dispatch.assert_called_once_with('graph.read', {})

    dispatch.reset_mock()
    authenticate.side_effect = ConnectionRefusedError('Master unavailable')
    instance.handle_syscall(connection, request)
    dispatch.assert_not_called()
    assert 'Master unavailable' in connection.sendall.call_args.args[0].decode()


@pytest.mark.parametrize('failed', [False, True])
def test_login_bounds_readiness_and_restores_timeouts(monkeypatch, failed):
    def request(client, operation, arguments=None, on_output=None):
        if operation == 'master.start':
            assert client.connect_timeout == client.response_timeout == 5
            return {'host': '127.0.0.1', 'port': 45001}
        assert 0 < client.connect_timeout <= 2
        assert 0 < client.response_timeout <= 5
        if failed:
            raise RuntimeError('Authentication failed')
        return 0

    monkeypatch.setattr(FireForgeClient, 'request', request)
    client = FireForgeClient(connect_timeout=2, response_timeout=None)
    if failed:
        with pytest.raises(RuntimeError, match='Authentication failed'):
            client.login('bob', 'test')
        assert client.port is None
    else:
        client.login('bob', 'test')
    assert client.connect_timeout == 2
    assert client.response_timeout is None


@pytest.mark.parametrize('response_timeout', [None, 0.05])
def test_quiet_response_wait_is_independent_of_connection_timeout(response_timeout):
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        server.listen()
        requests = []

        def serve():
            connection, _ = server.accept()
            with connection:
                with connection.makefile('r', encoding='utf-8') as request:
                    requests.append(json.loads(request.readline()))
                sleep(0.2)
                try:
                    connection.sendall(b'{"result": 7}\n')
                except OSError:
                    pass

        thread = Thread(target=serve)
        thread.start()
        client = FireForgeClient(port=server.getsockname()[1], connect_timeout=0.05,
                                 response_timeout=response_timeout)
        try:
            if response_timeout is None:
                assert client.request('reconstruction.run') == 7
            else:
                with pytest.raises(TimeoutError):
                    client.request('reconstruction.run')
        finally:
            thread.join(5)
        assert not thread.is_alive()
        assert len(requests) == 1
