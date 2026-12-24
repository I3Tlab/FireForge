from gui.engine.neditor import render
from pathlib import Path
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import pytest

from fireforge.api.handlers import project as compilation
from gui.engine.console import console
from gui.ui import layout
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.fixture
def validation_menu(neditor):
    layout.build_menubar()
    with dpg.child_window(tag="console_content_window", parent=neditor.root):
        dpg.add_group(tag="console_content")
    item, = [item for item in dpg.get_all_items()
             if dpg.get_item_type(item).endswith("::mvMenuItem") and dpg.get_item_label(item) == "Validate"]
    return neditor, item


def test_validate_without_project_reports_error_without_running_validator(validation_menu, monkeypatch):
    ui, item = validation_menu
    validator = Mock()
    monkeypatch.setattr(compilation, "GraphValidator", validator)

    ui.invoke(item)
    console.flush_console_messages()

    message, = ui.texts("console_content")
    assert "ERR - No project loaded." in message
    validator.assert_not_called()


def test_validate_menu_runs_directly_and_reports_logs_and_success(validation_menu, ff, recon):
    ui, item = validation_menu
    state.graph = recon
    state.project_name = "ui_pipeline"
    render.rebuild_node_editor(flush=False)
    windows = {item for item in dpg.get_all_items() if dpg.get_item_type(item).endswith("::mvWindowAppItem")}

    ui.invoke(item)
    console.flush_console_messages()

    messages = ui.texts("console_content")
    lines = Path(ff.constants.VALIDATION_LOG).read_text().splitlines()
    assert len(messages) == len(lines) + 1
    assert all(line in message for line, message in zip(lines, messages))
    assert "OK - Graph 'ui_pipeline' successfully validated." in messages[-1]
    assert {item for item in dpg.get_all_items() if dpg.get_item_type(item).endswith("::mvWindowAppItem")} == windows


def test_validate_reads_pending_parameter_edits_before_calling_validator(validation_menu, ff, monkeypatch):
    ui, item = validation_menu
    state.project_name = "ui_pipeline"
    received = []

    def run_validation(verbose):
        received.append((state.graph.nodes["node_1"].width, verbose))
        Path(ff.constants.VALIDATION_LOG).write_text("validated current UI parameters")

    validator = Mock()
    validator.validate.side_effect = run_validation
    factory = Mock(return_value=validator)
    monkeypatch.setattr(compilation, "GraphValidator", factory)
    dpg.set_value("node_1_width", 73)

    ui.invoke(item)

    factory.assert_called_once_with(state.graph, stdout=print)
    assert received == [(73, True)]


def test_failed_validation_does_not_report_success_or_open_dialog(validation_menu):
    ui, item = validation_menu
    state.project_name = "invalid_pipeline"

    with pytest.raises(RuntimeError, match="ValidationError: No Input Node Detected"):
        ui.invoke(item)
    console.flush_console_messages()

    assert not any("successfully validated" in message for message in ui.texts("console_content"))
    assert not dpg.does_item_exist("validation_window")
