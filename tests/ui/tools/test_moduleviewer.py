from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.tools.moduletools import moduleviewer


pytestmark = pytest.mark.ui


@pytest.fixture
def modules(ui, ff, monkeypatch):
    return ui


@pytest.fixture
def compiled_module(modules, ff):
    path = Path(ff.constants.OUTPUT_DIR) / "example.py"
    path.write_text("FIREFORGE = True\nVALUE = 'example pipeline'\n")
    moduleviewer.open_moduleviewer()
    return path


def test_subgraph_summary_shows_class_and_internal_name(modules, ff):
    path = Path(ff.constants.SUBGRAPH_OUTPUT_DIR) / "custom.py"
    path.write_text("class CustomSubgraph:\n    NAME = 'custom'\n    SUBGRAPH = True\n")
    moduleviewer.open_moduleviewer()
    modules.invoke(modules.find("custom.py", "moduleviewer_window"))
    texts = modules.texts("module_file_summary")
    assert "Class Name: CustomSubgraph" in texts
    assert "Internal Name: custom" in texts


def test_view_button_displays_numbered_source(modules, compiled_module):
    modules.invoke(modules.find("example.py", "moduleviewer_window"))
    modules.invoke(modules.find("View", "module_file_summary"))
    assert "   1 | FIREFORGE = True\n   2 | VALUE = 'example pipeline'" in modules.texts("view_module")


def test_rename_input_normalizes_extension_and_closes_dialogs(modules, compiled_module):
    modules.invoke(modules.find("example.py", "moduleviewer_window"))
    modules.invoke(modules.find("Rename", "module_file_summary"))
    dpg.set_value("new_module_filename", "  renamed  ")
    modules.invoke("new_module_filename", "  renamed  ")
    assert not compiled_module.exists()
    assert compiled_module.with_name("renamed.py").exists()
    modules.find("renamed.py", "moduleviewer_window")
    assert not dpg.does_item_exist("rename_module")
    assert not dpg.does_item_exist("module_file_summary")


def test_blank_module_name_keeps_rename_dialog_open(modules, compiled_module):
    modules.invoke(modules.find("example.py", "moduleviewer_window"))
    modules.invoke(modules.find("Rename", "module_file_summary"))
    dpg.set_value("new_module_filename", " ")
    modules.invoke("new_module_filename", " ")
    assert compiled_module.exists()
    assert dpg.does_item_exist("rename_module")


def test_delete_confirmation_updates_module_list_and_closes_popup(modules, compiled_module):
    modules.invoke(modules.find("example.py", "moduleviewer_window"))
    modules.invoke(modules.find("Delete", "module_file_summary"))
    assert compiled_module.exists()
    modules.invoke(modules.find("Delete", "delete_module"))
    assert not compiled_module.exists()
    assert "No Graph modules detected." in modules.texts("moduleviewer_window")
    assert not dpg.does_item_exist("module_file_summary")
    assert not dpg.does_item_exist("delete_module")


def test_reopening_moduleviewer_closes_file_dialogs(modules, compiled_module):
    modules.invoke(modules.find("example.py", "moduleviewer_window"))
    modules.invoke(modules.find("Rename", "module_file_summary"))
    moduleviewer.open_moduleviewer()
    assert not dpg.does_item_exist("module_file_summary")
    assert not dpg.does_item_exist("rename_module")
    modules.find("example.py", "moduleviewer_window")
