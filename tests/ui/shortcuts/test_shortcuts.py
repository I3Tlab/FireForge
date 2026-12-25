import dearpygui.dearpygui as dpg
import pytest

from gui import shortcuts
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("handler, key, action", [
    (shortcuts.copy_cb, dpg.mvKey_C, "copy_selected_nodes"),
    (shortcuts.paste_cb, dpg.mvKey_V, "paste_cache"),
])
@pytest.mark.parametrize("control", [False, True])
def test_editor_shortcut_requires_control_modifier(ui, monkeypatch, handler, key, action, control):
    calls = []
    monkeypatch.setattr(shortcuts, action, lambda: calls.append(action))
    ui.inputs.keys = {dpg.mvKey_LControl} if control else set()
    handler(None, key)
    assert calls == ([action] if control else [])


@pytest.mark.parametrize("widget", ["mvInputText", "mvInputInt"])
def test_delete_key_in_input_control_does_not_delete_selected_node(neditor, widget):
    neditor.select_nodes("node_1")
    if widget == "mvInputText":
        focused = dpg.add_input_text(parent=neditor.root)
    else:
        focused = dpg.get_alias_id("node_1_width")
    neditor.inputs.focused = focused
    shortcuts.delete_selected_nodes_cb(None, dpg.mvKey_Delete)
    assert dpg.does_item_exist("node_1")


@pytest.mark.parametrize("stale_focus", [False, True])
def test_delete_key_deletes_selection_and_widgets(neditor, stale_focus):
    neditor.select_nodes("node_2")
    if stale_focus:
        focused = dpg.add_input_text(parent=neditor.root)
        dpg.delete_item(focused)
    else:
        focused = dpg.get_alias_id("node_editor_interface")
    neditor.inputs.focused = focused
    shortcuts.delete_selected_nodes_cb(None, dpg.mvKey_Delete)
    assert not dpg.does_item_exist("node_2")
    assert dpg.does_item_exist("node_1")
    assert state.graph.connections == []


def test_unrelated_key_does_not_delete_selection(neditor):
    neditor.select_nodes("node_2")
    shortcuts.delete_selected_nodes_cb(None, dpg.mvKey_A)
    assert dpg.does_item_exist("node_2")


@pytest.mark.parametrize("shift, expected", [(False, "save"), (True, "save_as")])
def test_save_shortcuts_dispatch_to_correct_dialog(ui, monkeypatch, shift, expected):
    calls = []
    monkeypatch.setattr(shortcuts, "on_save", lambda: calls.append("save"))
    monkeypatch.setattr(shortcuts, "on_save_as", lambda: calls.append("save_as"))
    ui.inputs.keys = {dpg.mvKey_LControl} | ({dpg.mvKey_LShift} if shift else set())
    shortcuts.save_cb(None, dpg.mvKey_S)
    shortcuts.saveas_cb(None, dpg.mvKey_S)
    assert calls == [expected]
