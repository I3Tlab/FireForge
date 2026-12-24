from pathlib import Path

from gui import constants as gui_constants

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.graph import compile as dialog
from fireforge.api.handlers import project as compilation
from fireforge.state import state


pytestmark = pytest.mark.ui


def test_compile_without_project_displays_message_and_opens_no_dialog(ui, ff):
    dialog.on_compile()
    assert not dpg.does_item_exist("compilation_window")
    assert "No project loaded" in Path(gui_constants.CONSOLE_GUI_LOG).read_text()


def test_debug_checkbox_enables_and_disables_folder_field(ui):
    state.project_name = "ui_pipeline"
    dialog.on_compile_graph()
    assert not dpg.get_item_configuration("enter_debug_name")["enabled"]
    dpg.set_value("select_debug_mode", True)
    ui.invoke("select_debug_mode", True)
    assert dpg.get_item_configuration("enter_debug_name")["enabled"]
    dpg.set_value("select_debug_mode", False)
    ui.invoke("select_debug_mode", False)
    assert not dpg.get_item_configuration("enter_debug_name")["enabled"]


@pytest.mark.parametrize("debug", [False, "named_capture"])
def test_compile_button_forwards_widget_values_and_named_debug_folder(neditor, ff, monkeypatch, debug):
    received = {}

    class Compiler:
        def __init__(self, graph, output_file, template_file, stdout):
            assert stdout is print
            self.output_path = str(Path(ff.constants.OUTPUT_DIR) / output_file)
            received.update(graph=graph, output_file=output_file, template_file=template_file)

        def compile(self, **kwargs):
            received.update(kwargs)

    monkeypatch.setattr(compilation, "GraphCompiler", Compiler)
    Path(ff.constants.COMPILATION_LOG).write_text("compiled UI request")
    state.project_name = "ui_pipeline"
    dialog.on_compile()
    assert dpg.get_value("output_filename") == "ui_pipeline.py"
    assert dpg.get_item_configuration("select_template")["items"] == [
        "template_2d_slice.py", "template_2d_volume.py", "template_3d_volume.py"]
    dpg.set_value("output_filename", " custom_pipeline.py ")
    dpg.set_value("node_1_width", 73)
    if debug:
        dpg.set_value("select_debug_mode", True)
        neditor.invoke("select_debug_mode", True)
        dpg.set_value("enter_debug_name", " named_capture ")
    neditor.invoke(neditor.find("Compile", "compilation_window"))
    assert received["graph"].nodes["node_1"].width == 73
    assert received["output_file"] == "custom_pipeline.py"
    assert received["template_file"] == "template_2d_volume.py"
    assert received["debug"] == debug
    assert received["verbose"] is True
    assert not dpg.does_item_exist("compilation_window")
