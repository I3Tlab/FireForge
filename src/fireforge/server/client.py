import os
import subprocess
import sys


import fireforge.constants as constants
from fireforge.server.log_utils import read_log_text, start_log_forwarder


def kill_client(client_process):
    try:
        client_process.terminate()
    except Exception:
        pass
    try:
        client_process.wait()
    except Exception:
        pass
    try:
        if client_process.stdout:
            client_process.stdout.close()
    except Exception:
        pass
    
def open_client(filename, port=9002, background=False, outfile=None, config=None, in_group=None, out_group=None, address=None, *, log_path=None):
    args = [
        sys.executable, '-u', '-m', 'fireforgeserver.client',
        os.path.abspath(filename), '-v', '--port', str(port),
    ]
    
    if outfile:
        args.extend(['-o', os.path.abspath(outfile)])
    if config:
        args.extend(['-c', f'fireforge.{config}'])
    if in_group:
        args.extend(['-g', in_group])
    if out_group:
        args.extend(['-G', out_group])
    if address:
        args.extend(['-a', address])

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    if background:
        process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env
        )
        process.log_thread = start_log_forwarder(process, log_path or constants.CLIENT_LOG)
        return process
    else:
        process = subprocess.Popen(
            args,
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

def list_client_output():
    return read_log_text(constants.CLIENT_LOG)


def simu_completed():
    return 'Session complete' in list_client_output()

    
