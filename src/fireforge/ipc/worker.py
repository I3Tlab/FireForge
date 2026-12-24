import argparse
from contextlib import redirect_stdout, redirect_stderr
import os
import signal
import traceback

from fireforge import constants
from fireforge.init.start import start_daemon
from fireforge.logger.file.daemon import DaemonLogger


def main(args=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=0)
    options = parser.parse_args(args)
    shutdown_signal = signal.SIGBREAK if os.name == 'nt' else signal.SIGTERM
    signal.signal(shutdown_signal, signal.default_int_handler)
    uid = os.environ.get('FIREFORGE_UID')
    master_port = int(os.environ.get('FIREFORGE_MASTER_PORT', constants.MASTER_PORT))
    client_address = os.environ.get('FIREFORGE_CLIENT_ADDRESS', 'local process')
    
    logger = DaemonLogger(constants.DAEMON_LOG)
    logger(f'FireForgeDaemon Started (uid={uid}) from client at: {client_address}', 'RUN')
    logger.write('_' * 64 + '\n')

    def on_ready(host, port):
        logger(f'FireForgeDaemon ready (uid={uid}) at {host}:{port}', 'READY')
        logger.write('_' * 64 + '\n')

    try:
        with redirect_stdout(logger), redirect_stderr(logger):
            return start_daemon(host=options.host, port=options.port, uid=uid,
                                master_port=master_port, on_ready=on_ready)
    except KeyboardInterrupt:
        logger('Shutdown requested during initialization.', 'INFO')
        return 0
    except Exception:
        logger(traceback.format_exc(), 'ERR')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
