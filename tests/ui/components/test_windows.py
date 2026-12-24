import dearpygui.dearpygui as dpg
import pytest

from gui.api.window import FireForgeWindow


pytestmark = pytest.mark.ui


def test_reopening_window_replaces_old_children(ui):
    window = FireForgeWindow("test_dialog", height=200, width=300, center=False)
    with window.open():
        previous = dpg.add_text("old")
    with window.open():
        dpg.add_text("new")
    assert not dpg.does_item_exist(previous)
    assert ui.texts(window.tag) == ["new"]


def test_window_close_removes_descendants_and_is_safe_twice(ui):
    window = FireForgeWindow("test_dialog", height=200, width=300, center=False)
    with window.open():
        item = dpg.add_text("child")
    window.close()
    window.close()
    assert not window.exists()
    assert not dpg.does_item_exist(item)


def test_window_exception_restores_container_stack(ui):
    window = FireForgeWindow("test_dialog", height=200, width=300, center=False)
    with pytest.raises(RuntimeError, match="interrupted"):
        with window.open():
            raise RuntimeError("interrupted construction")
    item = dpg.add_text("sibling")
    assert dpg.get_item_alias(dpg.get_item_parent(item)) == ui.root
