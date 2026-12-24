import threading
import time
from pathlib import Path
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import h5py
import numpy as np
import pytest

from fireforge.api.client import graph
from gui.engine.tools.data import datamanager, metric, simuviewer
from gui.engine.tools.debug import debugtool, logviewer
from gui.engine.tools.moduletools import modulesimu, moduleviewer


pytestmark = pytest.mark.core


@pytest.fixture
def widgets(connection, ff, monkeypatch):
    from gui import constants
    monkeypatch.setattr(constants, "CONSOLE_GUI_LOG", ff.tmp / "client" / "console.log")
    monkeypatch.setattr(dpg, "get_viewport_client_width", lambda: 1280)
    monkeypatch.setattr(dpg, "get_viewport_client_height", lambda: 900)
    dpg.create_context()
    yield
    dpg.destroy_context()


def texts():
    return [dpg.get_value(item) for item in dpg.get_all_items()
            if dpg.get_item_type(item).endswith("::mvText")]


def write_image(path, value=1):
    with h5py.File(path, "w") as output:
        output.create_dataset("images/image_0/data", data=np.full((8, 8), value, dtype=np.float32))


def test_data_and_module_callbacks_use_remote_files(widgets, ff):
    source = ff.tmp / "data" / "input.h5"
    source.write_bytes(b"dataset")
    datamanager.open_datamanager()
    assert datamanager.extract_file_info("input.h5")[0] == 7
    datamanager.open_rename_datafile_popup(None, None, "input.h5")
    dpg.set_value("new_data_filename", "renamed")
    datamanager.on_rename_datafile(None, None, "input.h5")
    assert not source.exists()
    assert (source.parent / "renamed.h5").read_bytes() == b"dataset"
    datamanager.on_delete_datafile(None, None, "renamed.h5")
    assert not (source.parent / "renamed.h5").exists()

    module = ff.tmp / "compiled" / "example.py"
    module.write_text("FIREFORGE = True\n# source contents\n")
    moduleviewer.open_moduleviewer()
    user_data = ({}, "graph", "example.py")
    moduleviewer.open_view_popup(None, None, user_data)
    assert any("source contents" in text for text in texts())
    moduleviewer.open_rename_popup(None, None, user_data)
    dpg.set_value("new_module_filename", "renamed")
    moduleviewer.on_rename_file(None, None, user_data)
    assert not module.exists()
    moduleviewer.on_delete_file(None, None, ({}, "graph", "renamed.py"))
    assert not (module.parent / "renamed.py").exists()


def test_metrics_and_simulation_file_controls(widgets, ff):
    source = ff.tmp / "output" / "first.h5"
    write_image(source)
    metric.open_metric()
    metric.run_metric()
    assert "NMSE" in texts() and "SSIM" in texts()
    assert "Slice 1 / 1" in texts()
    simuviewer.open_simuviewer()
    assert simuviewer.get_outfiles() == ["first.h5"]
    simuviewer.open_rename_outfile_popup()
    dpg.set_value("new_outfile_filename", "second")
    simuviewer.on_rename_outfile(None, None, "first.h5")
    assert not source.exists()
    assert len(simuviewer.extract_data("second.h5")) == 1
    simuviewer.on_delete_outfile(None, None, "second.h5")
    assert simuviewer.get_outfiles() == []


def test_debug_trace_and_log_view_use_api(widgets, ff):
    graph.add_node("source", "input_img")
    folder = ff.tmp / "debug" / "capture"
    folder.mkdir()
    np.save(folder / "source_image.npy", np.zeros((4, 5)))
    debugtool.open_debugtool()
    dpg.set_value("debug_capture_selector", "capture")
    debugtool.rebuild_debugtool()
    debugtool.on_run_debug(None, None, "capture")
    assert any("4 x 5" in text for text in texts())
    Path(ff.constants.SERVER_LOG).write_text("daemon server output")
    assert "daemon server output" in logviewer.get_log_contents("Server Output")
    from gui.engine.console import console
    console.init_console_log("local console")
    assert "local console" in logviewer.get_log_contents("Console Output")


@pytest.mark.parametrize("cancel", [False, True])
def test_simulation_streams_and_cancels_over_ipc(widgets, ff, monkeypatch, cancel):
    from fireforge.api.handlers import execution
    started = threading.Event()
    finished = threading.Event()
    def simulate(module, source, output, **options):
        started.set()
        options["on_output"]("server", "server line\n")
        options["on_output"]("client", "client line\n")
        if cancel:
            assert options["cancel"].wait(5)
        else:
            assert finished.wait(5)
        return {"passed": not cancel, "output": output,
                "server_log": "server line\n", "client_log": "client line\n"}
    monkeypatch.setattr(execution, "run_simulation", simulate)
    monkeypatch.setattr(modulesimu, "state", modulesimu.ModuleSimuState())
    modulesimu.open_modulesimu()
    dpg.set_value("module_selector", "example.py")
    dpg.set_value("infile_selector", "input.h5")
    modulesimu.start_simulation_cb()
    try:
        assert started.wait(5)
        deadline = time.monotonic() + 5
        while "server line" not in dpg.get_value("modulesimu_server_text") and time.monotonic() < deadline:
            modulesimu.rebuild_simu_logs()
            time.sleep(0.01)
        assert modulesimu.state.running
        assert "server line" in dpg.get_value("modulesimu_server_text")
        if cancel:
            modulesimu.stop_simulation_cb()
        else:
            finished.set()
        deadline = time.monotonic() + 5
        while modulesimu.state.running and time.monotonic() < deadline:
            modulesimu.rebuild_simu_logs()
            time.sleep(0.01)
        assert not modulesimu.state.running
        assert modulesimu.state.simu_status == ("NOT RUNNING" if cancel else "PASS")
        assert dpg.get_value("modulesimu_client_text") == "client line\n"
    finally:
        finished.set()
        modulesimu.state.cancel.set()


def test_phantom_and_template_callbacks_use_existing_api(widgets, ff, monkeypatch):
    from fireforge.api.handlers import data as handler
    from gui.engine.data import phantom
    from gui.engine.graph import compile as compilation
    created = []
    def create(**options):
        created.append(options)
        Path(options["filename"]).write_bytes(b"phantom")
    monkeypatch.setattr(handler, "create", create)
    phantom.open_generate_phantom()
    phantom.generate_phantom_cb()
    assert (ff.tmp / "data" / "phantom.h5").read_bytes() == b"phantom"
    assert created[0]["matrix_size"] == 256
    assert created[0]["coils"] == 8
    # Repeating must retain the backend's refusal to overwrite an existing dataset.
    phantom.open_generate_phantom()
    phantom.generate_phantom_cb()
    assert len(created) == 1

    templates = ff.tmp / "template_root" / "templates"
    templates.mkdir(parents=True)
    (templates / "template.py").write_text("# template")
    (templates.parent / "other.py").write_text("# not a compilation template")
    monkeypatch.setattr(ff.constants, "GLOBAL_TEMPLATE_PATH", str(templates.parent))
    compilation.on_compile_graph()
    assert dpg.get_item_configuration("select_template")["items"] == ["template.py"]
    from fireforge.api.client import compilation as api
    assert api.list_templates() == ["template.py"]


def test_reconstruction_failure_preserves_output_and_status(widgets, monkeypatch):
    from fireforge.api.handlers import execution
    def fail(*args, **options):
        raise ValueError("Invalid reconstruction input")
    monkeypatch.setattr(execution, "run_simulation", fail)
    monkeypatch.setattr(modulesimu, "state", modulesimu.ModuleSimuState())
    modulesimu.open_modulesimu()
    modulesimu.start_simulation_cb()
    deadline = time.monotonic() + 5
    while modulesimu.state.running and time.monotonic() < deadline:
        modulesimu.rebuild_simu_logs()
        time.sleep(0.01)
    assert not modulesimu.state.running
    assert modulesimu.state.simu_status == "FAIL"
    assert "Invalid reconstruction input" in dpg.get_value("modulesimu_server_text")


@pytest.mark.parametrize("running", [False, True])
def test_main_loop_keeps_rendering_during_reconstruction(connection, monkeypatch, running):
    from gui import main
    for name in ("init", "login", "apply_global_theme",
                 "init_handlers", "resize_callback", "update_panel_resize",
                 "flush_console_messages", "flush_console_scroll"):
        monkeypatch.setattr(main, name, Mock())
    monkeypatch.setattr(modulesimu, "state", modulesimu.ModuleSimuState())
    modulesimu.state.running = running
    for name in ("create_viewport", "configure_viewport", "setup_dearpygui", "show_viewport",
                 "set_viewport_resize_callback", "render_dearpygui_frame"):
        monkeypatch.setattr(dpg, name, Mock())
    monkeypatch.setattr(dpg, "is_dearpygui_running", Mock(side_effect=[True, False]))
    monkeypatch.setattr(main.time, "time", Mock(side_effect=[0, 1, 2]))
    monkeypatch.setattr(main.time, "sleep", Mock())
    poll = Mock()
    monkeypatch.setattr(main, "update_server_output", poll)
    main.run()
    assert poll.call_count == (0 if running else 1)
    dpg.render_dearpygui_frame.assert_called_once_with()


def test_subgraph_module_callbacks_use_backend_registration(widgets, monkeypatch):
    from fireforge.api.client import compilation, project, registry
    project.new("reusable", is_subgraph=True)
    for nid, kind in (("inp", "input_subgraph"), ("ifft", "ifft2c"),
                      ("rss", "rss"), ("out", "output_subgraph")):
        graph.add_node(nid, kind)
    graph.connect("inp", "node", "ifft", "kspace")
    graph.connect("ifft", "coil_img", "rss", "coil_img")
    graph.connect("rss", "img", "out", "node")
    project.compile_project(class_name="Reusable")
    files = {entry["name"]: entry for entry in compilation.list_library("subgraph_modules")}
    assert files["reusable.py"]["class_name"] == "Reusable"
    user_data = (files, "subgraph", "reusable.py")
    moduleviewer.open_moduleviewer()
    moduleviewer.open_file_popup(None, None, user_data)
    assert "Class Name: Reusable" in texts()
    monkeypatch.setattr(moduleviewer, "rebuild_pallete", Mock())
    moduleviewer.open_rename_popup(None, None, user_data)
    dpg.set_value("new_module_filename", "renamed.py")
    moduleviewer.on_rename_file(None, None, user_data)
    assert "reusable" in registry.read()
    moduleviewer.on_delete_file(None, None, ({}, "subgraph", "renamed.py"))
    assert "reusable" not in registry.read()


