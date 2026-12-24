from functools import partial
from pathlib import Path
from threading import Event, Lock

from fireforge import constants
from fireforge.api.handlers.file import resolve as resolve_file
from fireforge.api.registry import syscall
from fireforge.server import server
from fireforge.simu.simulation import run_simulation
from fireforge.state import state, state_manager


reconstruction_lock = Lock()
reconstruction = {"cancel": None}


@syscall("reconstruction.run")
def reconstruct(module, infile, outfile="output.h5", port=0, in_group=None, out_group=None, verbose=False, stream=None):
    @state_manager
    def resolve():
        root = Path(constants.OUTPUT_DIR).resolve()
        path = resolve_file('modules', module)
        return (path.relative_to(root).as_posix(), str(resolve_file('input', infile)),
                str(resolve_file('output', outfile)))

    with reconstruction_lock:
        if reconstruction["cancel"] is not None:
            raise ValueError("A reconstruction is already running.")
        cancel = Event()
        reconstruction["cancel"] = cancel
    try:
        module, source, output = resolve()
        options = {"port": port, "in_group": in_group, "out_group": out_group, "cancel": cancel}
        if verbose:
            options["on_output"] = partial(show_output, stream)
        result = run_simulation(module, source, output, **options)
        return dict(result, output=str(result["output"]))
    finally:
        with reconstruction_lock:
            reconstruction["cancel"] = None


def show_output(stream, source, text):
    for line in text.splitlines():
        print(f"[{source}] {line}", file=stream, flush=True)


@syscall("reconstruction.cancel")
def cancel_reconstruction():
    with reconstruction_lock:
        cancel = reconstruction["cancel"]
        if cancel is not None:
            cancel.set()
        return {"cancelled": cancel is not None}


@syscall("server.start")
@state_manager
def start_server(port, config=None):
    if state.SERVER_PROCESS is not None and state.SERVER_PROCESS.poll() is None:
        raise ValueError("Server process is already running.")
    state.SERVER_PROCESS = (server.open_server(port, background=True, multiprocessing=True) if config is None
                            else server.open_server(port, background=True, default_config=config,
                                                    multiprocessing=True))
    state.PORT = port
    return {"port": port}


@syscall("server.stop")
@state_manager
def stop_server():
    running = state.SERVER_PROCESS is not None
    if running:
        server.kill_server(state.SERVER_PROCESS)
    state.SERVER_PROCESS = None
    state.PORT = None
    return {"stopped": running}


@syscall("server.status")
@state_manager
def server_status():
    process = state.SERVER_PROCESS
    return {"running": process is not None and process.poll() is None,
            "port": state.PORT, "pid": None if process is None else process.pid}
