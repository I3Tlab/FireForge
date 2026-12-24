import errno
import socket

from fireforge import constants
from fireforge.logger.stdout.logger import stdoutlogger


def check_session():
    host, port = constants.IPC_HOST, constants.IPC_PORT
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
                    connection.settimeout(0.5)
                    if connection.connect_ex((host, port)) == 0:
                        raise OSError(errno.EADDRINUSE, 'Address already in use')
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            probe.bind((host, port))
        except OSError as error:
            if error.errno == errno.EADDRINUSE:
                stdoutlogger(f'Port {host}:{port} is already in use. A FireForge session or another process may be running.', 'WARN')
            else:
                stdoutlogger(f'Cannot start FireForge environment on {host}:{port}: {error}', 'ERR')
            
            raise RuntimeError(f'Cannot start FireForge environment on {host}:{port}: {error}')

