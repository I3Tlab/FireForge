from unittest.mock import Mock
from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from gui.engine import server
from fireforge.state import state
from fireforge.server import server as server_backend


pytestmark = pytest.mark.ui


@pytest.fixture
def controls(ui, monkeypatch):
    process = Mock(pid=1234)
    process.poll.return_value = None
    launch = Mock(return_value=process)
    kill = Mock()
    monkeypatch.setattr(server_backend, "open_server", launch)
    monkeypatch.setattr(server_backend, "kill_server", kill)
    from fireforge import constants
    for name in ("first.py", "selected.py"):
        (Path(constants.OUTPUT_DIR) / name).write_text("FIREFORGE = True\n")
    server.server_creation_prompt()
    dpg.set_value("server_port", 9123)
    dpg.set_value("select_config_file", "selected.py")
    return ui, process, launch, kill


@pytest.mark.parametrize("action", ["stop", "close"])
def test_server_dialog_launches_selected_module_and_stops_process(controls, action):
    ui, process, launch, kill = controls
    ui.invoke(ui.find("Launch Server", server.SERVER_CREATION_WINDOW.tag))

    launch.assert_called_once_with(9123, background=True, default_config="fireforge.selected",
                                   multiprocessing=True)
    assert state.SERVER_PROCESS is process and state.PORT == 9123
    assert not dpg.does_item_exist(server.SERVER_CREATION_WINDOW.tag)
    assert "PORT: 9123" in ui.texts(server.SERVER_WINDOW.tag)

    if action == "stop":
        ui.invoke(ui.find("STOP SERVER", server.SERVER_WINDOW.tag))
    else:
        callback = dpg.get_item_configuration(server.SERVER_WINDOW.tag)["on_close"]
        dpg.run_callbacks([(callback, server.SERVER_WINDOW.tag, None, None)])

    kill.assert_called_once_with(process)
    assert state.SERVER_PROCESS is None and state.PORT is None
    assert not dpg.does_item_exist(server.SERVER_WINDOW.tag)
    server.on_server_close()
    kill.assert_called_once_with(process)


def test_cancel_launch_dialog_does_not_start_or_stop_server(controls):
    _, _, launch, kill = controls
    callback = dpg.get_item_configuration(server.SERVER_CREATION_WINDOW.tag)["on_close"]
    dpg.run_callbacks([(callback, server.SERVER_CREATION_WINDOW.tag, None, None)])
    launch.assert_not_called()
    kill.assert_not_called()
    assert state.SERVER_PROCESS is None and state.PORT is None
    assert not dpg.does_item_exist(server.SERVER_CREATION_WINDOW.tag)


def test_launch_failure_reports_error_and_keeps_dialog_available(controls, monkeypatch):
    ui, _, launch, kill = controls
    launch.side_effect = OSError("executable unavailable")
    messages = Mock()
    monkeypatch.setattr(server, "log", messages)
    ui.invoke(ui.find("Launch Server", server.SERVER_CREATION_WINDOW.tag))

    assert state.SERVER_PROCESS is None and state.PORT is None
    assert dpg.does_item_exist(server.SERVER_CREATION_WINDOW.tag)
    assert not dpg.does_item_exist(server.SERVER_WINDOW.tag)
    kill.assert_not_called()
    messages.assert_called_once_with("Could not launch server: OSError: executable unavailable", "ERR")


def test_server_output_refresh_replaces_stale_text_and_displays_errors(controls, ff):
    ui = controls[0]
    ui.invoke(ui.find("Launch Server", server.SERVER_CREATION_WINDOW.tag))
    output = Path(ff.constants.SERVER_LOG)
    output.write_text("Starting server\nReady\n")
    server.update_server_output()
    assert ui.texts("server_content") == ["Starting server", "Ready"]

    output.write_text("ERROR: reconstruction failed\n")
    server.update_server_output()
    assert ui.texts("server_content") == ["ERROR: reconstruction failed"]
    server.on_server_close()
    output.unlink()
    server.update_server_output()
    assert not dpg.does_item_exist("server_content")
