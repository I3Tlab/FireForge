import dearpygui.dearpygui as dpg
import pytest

from gui.engine.console import console, console_engine


pytestmark = pytest.mark.ui


@pytest.fixture
def terminal(ui):
    with dpg.child_window(tag="console_content_window", parent=ui.root):
        dpg.add_group(tag="console_content")
    dpg.add_input_text(tag="console_command", parent=ui.root, callback=console_engine.process_command)
    dpg.add_button(label="Clear", parent=ui.root, callback=console.clear_console)
    return ui


def test_queued_log_messages_appear_in_order_when_console_flushes(terminal):
    console.log("first UI message", "INFO")
    console.log("second UI message", "WARN")
    assert terminal.texts("console_content") == []
    console.flush_console_messages()
    contents = terminal.texts("console_content")
    assert "first UI message" in contents[0]
    assert "second UI message" in contents[1]
    widgets = terminal.widgets("console_content", "mvText")
    assert dpg.get_item_configuration(widgets[0])["color"] != dpg.get_item_configuration(widgets[1])["color"]


def test_clear_button_removes_visible_and_pending_messages(terminal):
    console.log("old visible text")
    console.flush_console_messages()
    console.log("stale queued text")
    terminal.invoke(terminal.find("Clear"))
    console.flush_console_messages()
    contents = terminal.texts("console_content")
    assert len(contents) == 1
    assert "Welcome to FireForge" in contents[0]
    assert "stale queued text" not in contents[0]


def test_whitespace_command_does_not_append_console_messages(terminal):
    dpg.set_value("console_command", "   ")
    terminal.invoke("console_command", "   ")
    console.flush_console_messages()
    assert terminal.texts("console_content") == []


def test_cli_command_is_rejected_by_gui_console(terminal):
    dpg.set_value("console_command", "nodes")
    terminal.invoke("console_command", "nodes")
    console.flush_console_messages()
    assert dpg.get_value("console_command") == ""
    assert any("'nodes' is not a valid command" in text
               for text in terminal.texts("console_content"))


def test_clear_command_still_works_in_gui_console(terminal):
    console.log("old text")
    console.flush_console_messages()
    dpg.set_value("console_command", "clear")
    terminal.invoke("console_command", "clear")
    console.flush_console_messages()
    assert dpg.get_value("console_command") == ""
    contents = terminal.texts("console_content")
    assert len(contents) == 1
    assert "Welcome to FireForge" in contents[0]


def test_console_scroll_finishes_after_scroll_extent_stabilizes(terminal):
    console.log("new line")
    console.flush_console_messages()
    console.flush_console_scroll()
    console.flush_console_scroll()
    assert not console.scroll_pending
