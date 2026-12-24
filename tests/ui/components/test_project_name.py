from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import pytest

from gui.engine import name
from gui.engine.console import console
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("submit", ["input", "button"])
def test_project_name_dialog_submits_trimmed_text_and_closes(ui, submit):
    received = []
    name.project_name(received.append, "Test Project", "Save", "original")
    assert dpg.get_value(name.PROJECT_NAME_INPUT) == "original"
    dpg.set_value(name.PROJECT_NAME_INPUT, "  renamed project  ")
    item = name.PROJECT_NAME_INPUT if submit == "input" else ui.find("Save", name.PROJECT_NAME_WINDOW)
    ui.invoke(item, "  renamed project  ")
    assert received == ["renamed project"]
    assert not dpg.does_item_exist(name.PROJECT_NAME_WINDOW)


def test_blank_project_name_keeps_dialog_open_without_calling_consumer(ui):
    received = []
    name.project_name(received.append, "Test Project", "Save", "")
    dpg.set_value(name.PROJECT_NAME_INPUT, "   ")
    ui.invoke(ui.find("Save", name.PROJECT_NAME_WINDOW))
    assert received == []
    assert dpg.does_item_exist(name.PROJECT_NAME_WINDOW)


@pytest.mark.parametrize("current_name", [None, "existing_project"])
def test_rename_project_updates_state_logs_success_and_refreshes_ui(ui, monkeypatch, current_name):
    state.project_name = current_name
    rebuild = Mock()
    monkeypatch.setattr(name, "rebuild_ui", rebuild)
    dpg.add_group(tag="console_content", parent=ui.root)

    name.on_name()
    assert dpg.get_value(name.PROJECT_NAME_INPUT) == (current_name or "")
    dpg.set_value(name.PROJECT_NAME_INPUT, "renamed_project")
    ui.invoke(ui.find("Enter", name.PROJECT_NAME_WINDOW))
    console.flush_console_messages()

    assert state.get_project_name() == "renamed_project"
    rebuild.assert_called_once_with(flush=False)
    message, = ui.texts("console_content")
    assert "OK - Project named to: renamed_project" in message
    assert not dpg.does_item_exist(name.PROJECT_NAME_WINDOW)


def test_closing_rename_dialog_keeps_project_without_logging_or_refreshing(ui, monkeypatch):
    state.project_name = "existing_project"
    rebuild = Mock()
    monkeypatch.setattr(name, "rebuild_ui", rebuild)
    dpg.add_group(tag="console_content", parent=ui.root)

    name.on_name()
    dpg.set_value(name.PROJECT_NAME_INPUT, "unsubmitted_name")
    callback = dpg.get_item_configuration(name.PROJECT_NAME_WINDOW)["on_close"]
    dpg.run_callbacks([(callback, name.PROJECT_NAME_WINDOW, None, None)])
    console.flush_console_messages()

    assert state.get_project_name() == "existing_project"
    rebuild.assert_not_called()
    assert ui.texts("console_content") == []
    assert not dpg.does_item_exist(name.PROJECT_NAME_WINDOW)
