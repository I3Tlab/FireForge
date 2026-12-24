import json
import socket
import traceback

from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from queue import SimpleQueue, Empty
from threading import Event, Lock
from time import perf_counter

from fireforge import constants, state_manager
from fireforge.api import dispatch, handlers
from fireforge.api.handlers.execution import cancel_reconstruction, stop_server
from fireforge.graph.graph import Graph
from fireforge.ipc.client import FireForgeClient
from fireforge.logger.file.daemon import DaemonLogger


def send(connection, **message):
    connection.sendall((json.dumps(message) + '\n').encode('utf-8'))


def client_output(connection, logger=None):
    def write(text):
        if text:
            if logger is not None:
                logger.write(text)
            send(connection, output=text)
        return len(text)

    return SimpleNamespace(write=write, flush=lambda: None)


class FireForgeDaemon:
    def __init__(self, server, shell=None, request_timeout=5.0, stop_event=None,
                 uid=None, master_port=None):
        self.server = server
        self.shell = shell
        self.request_timeout = request_timeout
        self.stop_event = Event() if stop_event is None else stop_event
        self.execution_lock = Lock()
        self.reconstruction_lock = Lock()
        self.uid = uid
        self.master_port = constants.MASTER_PORT if master_port is None else master_port
        self.master = FireForgeClient(port=self.master_port, connect_timeout=5, response_timeout=5)
        self.logger = DaemonLogger(constants.DAEMON_LOG)

    def handle(self, connection):
        connection.settimeout(self.request_timeout)
        try:
            with connection.makefile('r', encoding='utf-8') as request:
                line = request.readline()
                if not line.endswith('\n'):
                    raise ValueError('Expected a newline-terminated request.')
                args = json.loads(line)
        finally:
            connection.settimeout(None)
        if not isinstance(args, dict):
            raise ValueError('Expected a syscall request object.')
        return self.handle_syscall(connection, args)

    def handle_syscall(self, connection, request):
        started = perf_counter()
        operation = request.get('operation', 'invalid request')
        name = ' '.join(operation.split()) if isinstance(operation, str) else 'invalid request'
        status = 'OK'
        lifecycle = True
        try:
            if self.stop_event.is_set():
                raise RuntimeError('Daemon is shutting down.')
            if self.uid is not None:
                if request.get('uid') != self.uid:
                    raise PermissionError('UID does not own this daemon.')
                self.master.request('master.authenticate', {'uid': self.uid, 'pwd': request.get('pwd')})

            operation = request['operation']
            arguments = request.get('arguments', {})
            if not isinstance(operation, str) or not isinstance(arguments, dict):
                raise ValueError('Expected an operation string and an arguments object.')

            output = client_output(connection, self.logger)
            if operation in {'reconstruction.cancel', 'daemon.status'}:
                result = dispatch(operation, arguments)
            elif operation in {'reconstruction.run', 'daemon.stop'}:
                if operation == 'reconstruction.run':
                    arguments = {**arguments, 'stream': output}
                with self.reconstruction_lock:
                    if self.stop_event.is_set():
                        raise RuntimeError('Daemon is shutting down.')
                    result = dispatch(operation, arguments)
            else:
                with self.execution_lock, redirect_stdout(output), redirect_stderr(output):
                    if self.stop_event.is_set():
                        raise RuntimeError('Daemon is shutting down.')
                    result = dispatch(operation, arguments)
                    
            send(connection, result=result)
            if operation == 'daemon.stop':
                lifecycle = False
        except Exception as error:
            status = 'ERR'
            self.logger(traceback.format_exc(), 'ERR')
            send(connection, error={"type": type(error).__name__, "message": str(error)})
        finally:
            duration_ms = (perf_counter() - started) * 1000
            self.logger(f'{name} | duration={duration_ms:.1f}ms', status)

        return lifecycle

    def run(self):
        results = SimpleQueue()
        def serve(connection):
            with connection:
                try:
                    results.put(self.handle(connection))
                except Exception as error:
                    self.logger(traceback.format_exc(), 'ERR')
                    try:
                        send(connection, error={"type": type(error).__name__, "message": str(error)})
                    except OSError:
                        pass

        with ThreadPoolExecutor(max_workers=8, thread_name_prefix='fireforge-request') as requests:
            try:
                return self.accept_requests(requests, serve, results)
            except KeyboardInterrupt:
                self.stop_event.set()
                cancel_reconstruction()
                # A request may be registering its cancellation event as shutdown starts.
                while not self.reconstruction_lock.acquire(timeout=0.1):
                    cancel_reconstruction()
                self.reconstruction_lock.release()
                raise

    def accept_requests(self, requests, serve, results):
        while not self.stop_event.is_set():
            try:
                while True:
                    result = results.get_nowait()
                    if result is False:
                        return 0
            except Empty:
                pass
            
            try:
                connection, _ = self.server.accept()
            except socket.timeout:
                continue
            
            requests.submit(serve, connection)
        return 0


def init_daemon(*, host=None, port=None, on_ready=None, stop_event=None,
                uid=None, master_port=None):

    host = constants.IPC_HOST if host is None else host
    port = constants.IPC_PORT if port is None else port

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        try:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((host, port))
        except OSError as error:
            raise RuntimeError(f'Cannot start FireForge environment on {host}:{port}: {error}') from error
        try:
            state_manager.init()
            state_manager.set_project(Graph())
            server.listen()
            server.settimeout(0.5)
            host, port = server.getsockname()
            daemon = FireForgeDaemon(server, stop_event=stop_event, uid=uid, master_port=master_port)
            if on_ready is not None:
                on_ready(host, port)
            result = daemon.run()
        except KeyboardInterrupt:
            return 130
        finally:
            if state_manager.is_initialized:
                stop_server()

    return result
