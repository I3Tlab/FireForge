import dearpygui.dearpygui as dpg
import pytest

from gui.engine.neditor import pallete
from fireforge.nodelib.node import Node
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.ui


@pytest.fixture
def palette(ui):
    with dpg.child_window(tag="pallete_panel", parent=ui.root):
        dpg.add_input_text(tag="pallete_search", callback=pallete.rebuild_pallete)
    pallete.rebuild_pallete()
    return ui


def buttons(ui):
    return {dpg.get_item_user_data(item): item for item in ui.widgets("pallete_content", "mvButton")}


@pytest.mark.parametrize("query, expected", [
    ("CROP", {"crop", "kspace_center_crop"}),
    ("fft2", {"fft2c", "ifft2c"}),
    ("  gaussian blur  ", {"gaussian_blur"}),
    ("no such node", set()),
])
def test_search_input_callback_filters_visible_node_buttons(palette, query, expected):
    dpg.set_value("pallete_search", query)
    palette.invoke("pallete_search", query)
    assert set(buttons(palette)) == expected


def test_clearing_search_restores_all_node_buttons(palette):
    dpg.set_value("pallete_search", "crop")
    palette.invoke("pallete_search", "crop")
    dpg.set_value("pallete_search", "")
    palette.invoke("pallete_search", "")
    assert set(buttons(palette)) == {entry["u"] for entries in pallete.PALLETE.values() for entry in entries}


def test_palette_button_creates_node_and_controls_in_editor(palette, neditor):
    dpg.set_value("pallete_search", "crop")
    palette.invoke("pallete_search", "crop")
    palette.invoke(buttons(palette)["crop"])
    assert dpg.get_item_label("node_4") == "crop"
    assert dpg.get_value("node_4_width") == 512


def test_subgraph_palette_refresh_adds_and_removes_registered_button(palette, monkeypatch):
    custom = type("UITestSubgraph", (Node,), {"NAME": "ui_subgraph", "SUBGRAPH": True})
    monkeypatch.setitem(REGISTRY, "ui_subgraph", custom)
    pallete.rebuild_pallete()
    item = buttons(palette)["ui_subgraph"]
    assert dpg.get_item_label(item) == "UITestSubgraph"
    monkeypatch.delitem(REGISTRY, "ui_subgraph")
    pallete.rebuild_pallete()
    assert "ui_subgraph" not in buttons(palette)


def test_search_includes_subgraph_entries(palette, monkeypatch):
    custom = type("CustomReconstruction", (Node,), {"NAME": "ui_subgraph", "SUBGRAPH": True})
    monkeypatch.setitem(REGISTRY, "ui_subgraph", custom)
    dpg.set_value("pallete_search", "customrecon")
    palette.invoke("pallete_search", "customrecon")
    assert set(buttons(palette)) == {"ui_subgraph"}
