import pytest

from gui.engine.tools import stateviewer
from fireforge.state import state


pytestmark = pytest.mark.ui


def test_stateviewer_shows_live_project_and_dictionary_values(ui):
    state.project_name = "ui_project"
    state.node_pos = {"node_1": [20, 40]}
    stateviewer.open_stateviewer()
    texts = ui.texts("state_viewer_window")
    assert "name: ui_project" in texts
    assert "  node_1: [20, 40]" in texts
    assert "N/A" in texts


def test_reload_button_replaces_old_state_entries(ui):
    state.project_name = "before"
    stateviewer.open_stateviewer()
    state.project_name = "after"
    ui.invoke(ui.find("Reload", "state_viewer_window"))
    texts = ui.texts("state_viewer_window")
    assert "name: before" not in texts
    assert texts.count("name: after") == 1
