import json
import os
import signal
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from fireforge import constants
from fireforge.logger.stdout.logger import stdoutlogger

def send(connection, **message):
    connection.sendall((json.dumps(message) + '\n').encode('utf-8'))

def terminate_process(process, timeout=10):
    if process.poll() is not None:
        return

    try:
        shutdown_signal = signal.CTRL_BREAK_EVENT if os.name == 'nt' else signal.SIGTERM
        process.send_signal(shutdown_signal)
        process.wait(timeout=timeout)
        return
    except (OSError, subprocess.TimeoutExpired):
        pass

    if os.name == 'nt':
        result = subprocess.run(
            ['taskkill', '/PID', str(process.pid), '/T', '/F'],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode and process.poll() is None:
            raise RuntimeError(f'Cannot terminate worker process tree: {result.stderr.strip()}')
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=5)


class MasterDaemon:
    def __init__(self, accounts_path=None, user_root=None, port=None):
        self.accounts_path = Path(accounts_path or constants.ACCOUNTS_PATH)
        self.user_root = Path(user_root or constants.USER_BASE).resolve()
        self.port = constants.MASTER_PORT if port is None else port
        self.daemons = {}
        self.daemon_lock = Lock()
        self.server = None
        self.registry = {
            'master.start': self.start_daemon,
            'master.authenticate': self.authenticate,
        }

    def create_accounts(self):
        # A new installation starts with the built-in account; an existing file is never changed.
        account = {constants.BUILTIN_UID: {'password': constants.BUILTIN_PASSWORD}}
        try:
            descriptor = os.open(self.accounts_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return
        with os.fdopen(descriptor, 'w', encoding='utf-8') as accounts_file:
            json.dump({'users': account}, accounts_file, indent=4)
        stdoutlogger(f'Created {self.accounts_path} with the built-in account', 'INFO')

    def authenticate(self, uid, pwd):
        with self.accounts_path.open(encoding='utf-8') as accounts_file:
            users = json.load(accounts_file)['users']

        account = users.get(uid)
        if not isinstance(account, dict) or not isinstance(pwd, str):
            raise PermissionError('Invalid UID or password.')
        if account.get('password') != pwd or not account.get('enabled', True):
            raise PermissionError('Invalid UID or password.')
        return True

    def start_daemon(self, uid, pwd, host='127.0.0.1', port=0, client_address=None):
        self.authenticate(uid, pwd)
        if host != '127.0.0.1':
            raise ValueError('Managed daemons must bind to 127.0.0.1.')

        with self.daemon_lock:
            existing = self.daemons.get(uid)
            if existing is not None and existing['process'].poll() is None:
                stdoutlogger(f"Daemon reused: uid={uid} pid={existing['process'].pid} port={existing['port']}", 'INFO')
                return {'host': host, 'port': existing['port']}

            directory = (self.user_root / uid).resolve()
            if directory.parent != self.user_root:
                raise ValueError('User directory escapes the user root.')

            with socket.socket() as reservation:
                reservation.bind((host, port))
                port = reservation.getsockname()[1]

            env = os.environ.copy()
            env['FIREFORGE_USER_ROOT'] = str(directory)
            env['FIREFORGE_UID'] = uid
            env['FIREFORGE_MASTER_PORT'] = str(self.port)
            env['PYTHONIOENCODING'] = 'utf-8'
            
            if client_address is not None:
                env['FIREFORGE_CLIENT_ADDRESS'] = f'{client_address[0]}:{client_address[1]}'
            command = [
                sys.executable, '-u', '-m', 'fireforge.ipc.worker',
                '--host', host, '--port', str(port),
            ]
            if os.name == 'nt':
                process = subprocess.Popen(command, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            else:
                process = subprocess.Popen(command, env=env, start_new_session=True)
            self.daemons[uid] = {'process': process, 'port': port}
            stdoutlogger(f'Daemon launched: uid={uid} pid={process.pid} port={port}', 'INFO')
            return {'host': host, 'port': port}

    def handle(self, connection):
        connection.settimeout(5)
        try:
            with connection.makefile('r', encoding='utf-8') as request:
                message = json.loads(request.readline())
            arguments = message.get('arguments', {})

            operation = self.registry.get(message['operation'])
            if operation is None:
                raise ValueError('Expected master.start or master.authenticate.')
            if operation == self.start_daemon:
                arguments['client_address'] = connection.getpeername()
            result = operation(**arguments)
            send(connection, result=result)
        except Exception as error:
            send(connection, error={'type': type(error).__name__, 'message': str(error)})

    def run(self):
        def serve(connection):
            with connection:
                try:
                    self.handle(connection)
                except OSError:
                    pass

        exit_code = 0
        try:
            with socket.socket() as server:
                self.server = server
                server.bind(('127.0.0.1', self.port))
                server.listen()
                self.create_accounts()
                server.settimeout(0.5)
                self.port = server.getsockname()[1]
                stdoutlogger(f'FireForge Master started on 127.0.0.1:{self.port}', 'READY')
                with ThreadPoolExecutor(max_workers=8, thread_name_prefix='fireforge-master') as requests:
                    while True:
                        try:
                            connection, address = server.accept()
                        except socket.timeout:
                            continue
                        requests.submit(serve, connection)
        except KeyboardInterrupt:
            pass
        except OSError:
            if self.server is not None:
                raise
        finally:
            self.stop()
            for uid, daemon in self.daemons.items():
                try:
                    terminate_process(daemon['process'])
                    stdoutlogger(f"Daemon stopped: uid={uid} pid={daemon['process'].pid}", 'INFO')
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    exit_code = 1
                    stdoutlogger(f'Cannot stop daemon uid={uid}: {error}', 'ERR')
            self.daemons.clear()
        return exit_code

    def stop(self):
        if self.server is not None:
            server = self.server
            self.server = None
            try:
                server.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            server.close()
