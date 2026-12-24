from dataclasses import asdict

import numpy as np

from fireforge.api.handlers.file import resolve
from fireforge.api.registry import syscall
from fireforge.debugtool.debugger import Debugger
from fireforge.nodelib.engine.debug import save_debug_value
from fireforge.state import state, state_manager


@syscall("capture.inspect")
@state_manager
def inspect_capture(name):
    path = resolve('captures', name)
    return [asdict(record) for record in Debugger(state.graph, path).inspect()]


@syscall("capture.save")
@state_manager
def save_capture(infile, capture, variable):
    if not variable or any(c in variable for c in "/\\:"):
        raise ValueError("Expected a variable name without a path.")
    folder = resolve('captures', capture)
    folder.mkdir(parents=True, exist_ok=True)
    value = np.load(resolve('input', infile), allow_pickle=False)
    save_debug_value(value, str(folder), variable)
    return {"path": str(folder / (variable + ".npy"))}
