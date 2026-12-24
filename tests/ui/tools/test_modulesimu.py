import threading
import time
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.tools.moduletools import modulesimu


pytestmark = pytest.mark.ui


@pytest.fixture
def simulation(ui, monkeypatch):
    monkeypatch.setattr(modulesimu, "state", modulesimu.ModuleSimuState())
    modulesimu.open_modulesimu()
    dpg.set_value("module_selector", "example.py")
    dpg.set_value("infile_selector", "input.h5")
    yield ui
    if modulesimu.state.running:
        modulesimu.state.cancel.set()
        finish_simulation()


def finish_simulation():
    deadline = time.monotonic() + 5
    while modulesimu.state.running and time.monotonic() < deadline:
        modulesimu.rebuild_simu_logs()
        time.sleep(0.01)
    assert not modulesimu.state.running


@pytest.mark.parametrize("passed", [True, False])
def test_simulation_uses_reconstruction_and_derives_display_status_locally(simulation, monkeypatch, passed):
    caller = threading.get_ident()
    def run(module, infile, outfile, **options):
        assert threading.get_ident() != caller
        assert (module, infile, outfile) == ("example.py", "input.h5", "output.h5")
        assert options == {"verbose": True, "on_output": modulesimu.receive_simulation_output}
        return {"passed": passed, "server_log": "server output", "client_log": "client output"}

    monkeypatch.setattr(modulesimu.execution, "reconstruct", run)
    modulesimu.start_simulation_cb()
    assert modulesimu.state.simu_status == "RUNNING"
    finish_simulation()
    assert modulesimu.state.simu_status == ("PASS" if passed else "FAIL")
    assert dpg.get_value("modulesimu_server_text") == "server output"


def test_stop_requests_backend_cancellation_without_sending_display_state(simulation, monkeypatch):
    started, cancelled = threading.Event(), threading.Event()
    def run(*args, **options):
        started.set()
        assert cancelled.wait(5)
        return {"passed": False, "server_log": "stopped", "client_log": ""}

    cancel = Mock(side_effect=cancelled.set)
    monkeypatch.setattr(modulesimu.execution, "reconstruct", run)
    monkeypatch.setattr(modulesimu.execution, "cancel_reconstruction", cancel)
    modulesimu.start_simulation_cb()
    try:
        assert started.wait(5)
        modulesimu.stop_simulation_cb()
        assert cancelled.wait(5)
        cancel.assert_called_with()
        finish_simulation()
        assert modulesimu.state.simu_status == "NOT RUNNING"
    finally:
        cancelled.set()
