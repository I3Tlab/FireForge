from pathlib import Path

from gui import constants as gui_constants

import dearpygui.dearpygui as dpg
import numpy as np
import pytest

from gui.engine.tools.debug import debugtool, debugviewer
from fireforge.state import state


pytestmark = pytest.mark.ui


def test_debugviewer_folder_selection_replaces_capture_options(ui, ff):
    for folder, capture in (("first", "one.npy"), ("second", "two.npy")):
        path = Path(ff.constants.DEBUG_DIR) / folder
        path.mkdir()
        np.save(path / capture, np.ones((3, 4)))
    debugviewer.open_debugviewer()
    assert dpg.get_value("select_debug_folder_dv") == "first"
    assert dpg.get_item_configuration("capture_selector")["items"] == ["one.npy"]
    dpg.set_value("select_debug_folder_dv", "second")
    ui.invoke("select_debug_folder_dv", "second")
    assert dpg.get_item_configuration("capture_selector")["items"] == ["two.npy"]
    assert dpg.get_value("capture_selector") == "two.npy"


def test_view_capture_without_selection_opens_no_image_window(ui):
    debugviewer.open_debugviewer()
    ui.invoke("capture_viewer_btn")
    assert dpg.get_item_configuration("capture_viewer_btn")["enabled"]
    assert not dpg.does_item_exist(debugviewer.IMG_WINDOW)


def test_invalid_capture_reenables_view_button_and_displays_error(ui, ff):
    folder = Path(ff.constants.DEBUG_DIR) / "broken"
    folder.mkdir()
    (folder / "bad.npy").write_bytes(b"invalid numpy file")
    debugviewer.open_debugviewer()
    ui.invoke("capture_viewer_btn")
    assert dpg.get_item_configuration("capture_viewer_btn")["enabled"]
    assert not dpg.does_item_exist(debugviewer.IMG_WINDOW)
    assert "Could not load 'bad.npy'" in Path(gui_constants.CONSOLE_GUI_LOG).read_text()


def test_debugtool_without_captures_shows_empty_selector(ui):
    debugtool.open_debugtool()
    assert dpg.get_item_configuration("debug_capture_selector")["items"] == []
    assert dpg.get_value("debug_capture_selector") == ""
    assert not ui.widgets("debugtool_window", "mvTable")


@pytest.fixture
def capture_tool(ui, ff, recon):
    state.graph = recon
    folder = Path(ff.constants.DEBUG_DIR) / "capture"
    folder.mkdir()
    np.save(folder / "acq_kspace.npy", np.ones((2, 1, 6, 8), dtype=np.complex64))
    np.save(folder / "rss_img.npy", np.ones((1, 6, 8), dtype=np.float32))
    debugtool.open_debugtool()
    dpg.set_value("debug_capture_selector", "capture")
    ui.invoke("debug_capture_selector", "capture")
    return ui, folder


def test_run_trace_button_builds_tables_from_capture_metadata(capture_tool):
    ui, folder = capture_tool
    assert "Capture folder found - 2 array file(s)" in ui.texts("debugtool_body")
    ui.invoke(ui.find("Run Debug Trace", "debugtool_body"))
    texts = ui.texts("debugtool_results")
    assert "1. input_recon" in texts
    assert "4. output_img" in texts
    assert any("2 x 1 x 6 x 8" in text and "complex64" in text for text in texts)
    assert "not captured" in texts
    assert len(ui.widgets("debugtool_results", "mvTable")) == 4
    assert dpg.get_item_user_data(ui.find("Delete Captures", "debugtool_results")) == folder.name


def test_rerunning_trace_replaces_results_instead_of_appending(capture_tool):
    ui, _ = capture_tool
    run = ui.find("Run Debug Trace", "debugtool_body")
    ui.invoke(run)
    ui.invoke(run)
    assert len(ui.widgets("debugtool_results", "mvTable")) == 4
    assert ui.texts("debugtool_results").count("1. input_recon") == 1


def test_capture_delete_confirmation_can_cancel_then_delete(capture_tool):
    ui, folder = capture_tool
    ui.invoke(ui.find("Run Debug Trace", "debugtool_body"))
    delete = ui.find("Delete Captures", "debugtool_results")
    ui.invoke(delete)
    ui.invoke(ui.find("Cancel", "remove_debug_confirmation"))
    assert folder.exists()
    assert not dpg.does_item_exist("remove_debug_confirmation")
    ui.invoke(delete)
    ui.invoke(ui.find("Delete", "remove_debug_confirmation"))
    assert not folder.exists()
    assert not dpg.does_item_exist("remove_debug_confirmation")
    assert dpg.get_item_configuration("debug_capture_selector")["items"] == []
