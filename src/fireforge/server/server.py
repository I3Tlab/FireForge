import os
import socket
import subprocess
import sys


import fireforge.constants as constants
from fireforge.server.log_utils import read_log_text, start_log_forwarder


def kill_server(server_process):
    try:
        server_process.terminate()
    except Exception:
        pass
    try:
        server_process.wait()
    except Exception:
        pass
    try:
        if server_process.stdout:
            server_process.stdout.close()
    except Exception:
        pass
    
def check_port(port):
    with socket.socket() as probe:
        try:
            probe.bind(('0.0.0.0', port))
        except OSError as error:
            raise ValueError(f"Cannot use port {port}: {error.strerror}") from error


def open_server(port, background=False, default_config=None, *, log_path=None, multiprocessing=False):
    check_port(port)
    args = [
        sys.executable, '-u', '-m', 'fireforgeserver', '-v', '--port', str(port),
        '-d', default_config or 'fireforge.simplefft',
    ]
    if multiprocessing:
        args.append('-m')  # a new process per scan loads recompiled code

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    if background:
        process = subprocess.Popen(
            args=args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env
        )
        process.log_thread = start_log_forwarder(process, log_path or constants.SERVER_LOG)
        return process
    else:
        process = subprocess.Popen(
            args=args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env
        )
        
        try:
            for line in process.stdout:
                print(line, end='')
        finally:
            try:
                process.stdout.close()
            except Exception:
                pass

        process.wait()

def list_server_output():
    return read_log_text(constants.SERVER_LOG)


def detected_server_error():
    return 'error' in list_server_output().lower()
        
