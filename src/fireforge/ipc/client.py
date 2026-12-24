import json
import socket
from time import monotonic, sleep

from fireforge import constants

class FireForgeClient:
    def __init__(self, host=constants.IPC_HOST, port=constants.IPC_PORT,
                 connect_timeout=5.0, response_timeout=None, master_port=constants.MASTER_PORT):
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self.response_timeout = response_timeout
        self.master_port = master_port
        self.credentials = None

    def login(self, uid, pwd, timeout=60):
        self.credentials = {'uid': uid, 'pwd': pwd}
        self.port = None
        master = FireForgeClient(host=self.host, port=self.master_port,
                                 connect_timeout=5, response_timeout=5)
        endpoint = master.request('master.start', self.credentials)
        self.port = endpoint['port']
        deadline = monotonic() + timeout
        connect_timeout = self.connect_timeout
        response_timeout = self.response_timeout
        try:
            while True:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError('Daemon did not become available before login timed out.')
                self.connect_timeout = min(5 if connect_timeout is None else connect_timeout, remaining)
                self.response_timeout = min(5, remaining)
                try:
                    self.request('daemon.status')
                    return
                except (ConnectionRefusedError, TimeoutError):
                    sleep(0.05)
        except Exception:
            self.port = None
            raise
        finally:
            self.connect_timeout = connect_timeout
            self.response_timeout = response_timeout

    def request(self, operation, arguments=None, on_output=None):
        payload = {"operation": operation, "arguments": arguments if arguments is not None else {}}
        if self.port is None:
            raise ConnectionError('Login has not completed.')

        if self.credentials is not None:
            payload.update(self.credentials)

        with socket.create_connection((self.host, self.port), timeout=self.connect_timeout) as connection:
            connection.settimeout(self.response_timeout)
            connection.sendall((json.dumps(payload) + '\n').encode('utf-8'))
            with connection.makefile('r', encoding='utf-8') as response:
                for line in response:
                    message = json.loads(line)
                    if 'output' in message:
                        if on_output is None:
                            print(message['output'], end='', flush=True)
                        else:
                            on_output(message['output'])
                    if 'error' in message:
                        error = message['error']
                        raise RuntimeError(f"{error['type']}: {error['message']}")
                    if 'result' in message:
                        return message['result']

        raise ConnectionError('FireForge disconnected before returning a result.')
