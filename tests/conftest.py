import importlib.util
import json
import sys
import threading
import types
from copy import deepcopy
from pathlib import Path

import pytest

REDIRECTS = {
    "OUTPUT_DIR": "compiled",
    "DEBUG_DIR": "debug",
    "MANIFEST_DIR": "manifests",
    "CUSTOM_DIR": "custom",
    "SAVE_PATH": "graphs",
    "SAVE_SUBGRAPH_PATH": "subgraphs",
    "INPUT_DATA_PATH": "data",
    "OUTPUT_DATA_PATH": "output",
    "SUBGRAPH_OUTPUT_DIR": "subgraphs/compiled",
    "SUGBRAPH_ENGINE_OUTPUT_DIR": "subgraphs/engines",
}
LOGS = ["DAEMON_LOG", "SERVER_LOG", "CLIENT_LOG", "COMPILATION_LOG",
        "SUBGRAPH_COMPILATION_LOG", "VALIDATION_LOG"]


def pytest_configure(config):
    for marker, description in (
        ("core", "Graph, compiler, manager, manifest and subgraph contracts"),
        ("nodes", "Built-in node contracts and numerical engine tests"),
        ("integration", "Compiled pipelines and real MRD runtime integration"),
        ("ui", "Headless DPG widgets, callbacks and editor workflows"),
        ("bart", "Requires the BART Python wrapper and binary"),
    ):
        config.addinivalue_line("markers", f"{marker}: {description}")


@pytest.fixture(autouse=True)
def headless_textures(monkeypatch):
    import dearpygui.dearpygui as dpg

    def texture(width, height, default_value, *, tag=0, parent=0, **_):
        return dpg.add_float_vect_value(default_value=list(default_value), tag=tag, parent=parent)

    for name in ("add_dynamic_texture", "add_static_texture", "add_raw_texture"):
        monkeypatch.setattr(dpg, name, texture)
    monkeypatch.setattr(dpg, "texture_registry", dpg.value_registry)
    monkeypatch.setattr(dpg, "add_texture_registry", dpg.add_value_registry)


@pytest.fixture(autouse=True)
def ff(tmp_path, monkeypatch):
    import fireforge.constants as constants
    from fireforge.api import transport
    monkeypatch.setattr(transport, "sender", None)

    sandbox = tmp_path / "fireforge"
    monkeypatch.setattr(constants, "USR", str(sandbox))
    for name, sub in REDIRECTS.items():
        target = sandbox / sub
        target.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(constants, name, str(target))
    (sandbox / "logs").mkdir()
    monkeypatch.setattr(constants, "LOG_PATH", str(sandbox / "logs"))
    monkeypatch.setattr(constants, "LOGDUMP_PATH", str(sandbox / "logs" / "dumps"))
    for name in LOGS:
        monkeypatch.setattr(constants, name, str(sandbox / "logs" / f"{name.lower()}.log"))

    (sandbox / "manifests" / constants.DEF_MNAME).write_text(json.dumps({
        "name": constants.DEF_MNAME, "registered_nodes": {},
        "registered_engines": {}, "pallete_positions": {},
    }))

    from fireforge.nodelib.registry import REGISTRY
    from fireforge.nodelib.palette import PALLETE, SG_PALLETE

    registry = dict(REGISTRY)
    palettes = [(palette, deepcopy(palette)) for palette in (PALLETE, SG_PALLETE)]
    modules = set(sys.modules)

    from fireforge.state import state, state_manager
    state_manager.init()
    monkeypatch.setattr(state, "project_name", None)
    monkeypatch.setattr(state, "project_path", None)
    try:
        yield types.SimpleNamespace(constants=constants, tmp=sandbox)
    finally:
        state_manager.shutdown()
        REGISTRY.clear()
        REGISTRY.update(registry)
        for palette, saved in palettes:
            palette.clear()
            palette.update(saved)
        for name in set(sys.modules) - modules:
            if name == "fireforge.usr" or name.startswith(("_fireforge_manifest_node_", "_ff_test_",
                                                         "fireforge.usr.")):
                sys.modules.pop(name, None)


def load_compiled(path):
    name = f"_ff_test_pipeline_{Path(path).stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def load_pipeline():
    return load_compiled


@pytest.fixture
def rng():
    import numpy as np

    return np.random.default_rng(20261120)


@pytest.fixture
def complex_array(rng):
    import numpy as np

    def make(shape, dtype=np.complex64):
        return (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)).astype(dtype)

    return make


@pytest.fixture
def subgraph():
    from fireforge.graph.graph import Graph

    graph = Graph(is_subgraph=True)
    for nid, kind in (("inp", "input_subgraph"), ("ifft", "ifft2c"),
                      ("rss", "rss"), ("out", "output_subgraph")):
        graph.add(nid, kind)
    graph.connect("inp", "node", "ifft", "kspace")
    graph.connect("ifft", "coil_img", "rss", "coil_img")
    graph.connect("rss", "img", "out", "node")
    return graph


@pytest.fixture
def recon():
    from fireforge.graph.graph import Graph

    g = Graph()
    for nid, kind in (("acq", "input_recon"), ("ifft", "ifft2c"), ("rss", "rss"), ("out", "output_img")):
        g.add(nid, kind)
    g.connect("acq", "kspace", "ifft", "kspace")
    g.connect("ifft", "coil_img", "rss", "coil_img")
    g.connect("rss", "img", "out", "img")
    return g


@pytest.fixture
def phantom():
    """Four-coil 32x32 ellipse with smooth, phase-varying, normalized sensitivities."""
    import numpy as np

    n = 32
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    image = (((x ** 2 / 0.6 + y ** 2 / 0.8) < 0.7) * (1 + 0.5 * (x > 0))).astype(np.complex64)
    angles = np.linspace(0, 2 * np.pi, 4, endpoint=False)
    csm = np.stack([
        np.exp(-((x - 0.9 * np.cos(a)) ** 2 + (y - 0.9 * np.sin(a)) ** 2) / 1.5)
        * np.exp(1j * a * x)
        for a in angles
    ])
    csm = (csm / np.sqrt(np.sum(np.abs(csm) ** 2, axis=0))).astype(np.complex64)
    kspace = np.fft.fftshift(
        np.fft.fft2(np.fft.ifftshift(csm * image, axes=(-2, -1)), norm="ortho"),
        axes=(-2, -1),
    ).astype(np.complex64)
    return types.SimpleNamespace(image=image, csm=csm, kspace=kspace, support=np.abs(image) > 0)


@pytest.fixture
def run_node():
    """Call a node's operation the way compiled pipelines do: node defaults, then overrides."""
    import importlib

    from fireforge.nodelib.registry import REGISTRY

    def run(name, *inputs, **params):
        node = REGISTRY[name]()
        operation = node.OPERATION
        assert len(inputs) == len(operation.args)
        function = getattr(importlib.import_module(operation.module), operation.function)
        values = {**vars(node), **params}
        assert set(params) <= set(vars(node)), f"unknown params for {name}: {set(params) - set(vars(node))}"
        kwargs = {}
        for key, param in operation.kwargs.items():
            value = values[param.name]
            kwargs[key] = param.converter(value) if param.converter else value
        return function(*inputs, **kwargs)

    return run


@pytest.fixture
def connection(ff):
    from fireforge.api.client import project
    from fireforge.ipc.daemon import init_daemon
    from fireforge.ipc.client import FireForgeClient
    from gui.init import configure_connection

    ready = threading.Event()
    stop = threading.Event()
    address = []
    errors = []

    def on_ready(host, port):
        address.extend((host, port))
        ready.set()

    def serve():
        try:
            init_daemon(host="127.0.0.1", port=0, on_ready=on_ready, stop_event=stop)
        except BaseException as error:
            errors.append(error)
            ready.set()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        assert ready.wait(10)
        assert not errors
        configure_connection(FireForgeClient(host=address[0], port=address[1]))
        project.new("ipc")
        yield tuple(address)
    finally:
        stop.set()
        thread.join(10)
        assert not thread.is_alive()
        assert not errors
