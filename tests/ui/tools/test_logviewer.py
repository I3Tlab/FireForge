from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.tools.debug import logviewer
from gui import constants as gui_constants


pytestmark = pytest.mark.ui


LOGS = [
    ("Server Output", "SERVER_LOG"), ("Client Output", "CLIENT_LOG"),
    ("Console Output", "CONSOLE_GUI_LOG"), ("Graph Compilation Log", "COMPILATION_LOG"),
    ("Subgraph Compilation Log", "SUBGRAPH_COMPILATION_LOG"), ("Validation Log", "VALIDATION_LOG"),
]


@pytest.mark.parametrize("label, constant", LOGS)
def test_log_selector_callback_displays_selected_file_with_line_numbers(ui, ff, label, constant):
    constants = gui_constants if constant == "CONSOLE_GUI_LOG" else ff.constants
    path = Path(getattr(constants, constant))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{label} first\n{label} second\n")
    logviewer.open_logviewer()
    combo, = ui.widgets("logviewer_window", "mvCombo")
    dpg.set_value(combo, label)
    ui.invoke(combo, label)
    assert dpg.get_value("selected_logviewer_content") == (
        f"   1 | {label} first\n   2 | {label} second")


def test_log_selection_refreshes_new_contents(ui, ff):
    path = Path(ff.constants.SERVER_LOG)
    path.write_text("first\n")
    logviewer.open_logviewer()
    combo, = ui.widgets("logviewer_window", "mvCombo")
    path.write_text("first\nsecond\n")
    ui.invoke(combo, "Server Output")
    assert dpg.get_value("selected_logviewer_content") == "   1 | first\n   2 | second"


def test_logviewer_displays_missing_file_message(ui):
    logviewer.open_logviewer()
    assert "File not found." in dpg.get_value("selected_logviewer_content")
