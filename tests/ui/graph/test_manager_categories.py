import importlib
import json

import dearpygui.dearpygui as dpg
import pytest

from gui.filesystem import organizer


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("kind, suffix", [("graph", ".ffg"), ("subgraph", ".ffsg")])
def test_manager_category_dropdown(ui, ff, monkeypatch, kind, suffix):
    module = importlib.import_module(f"gui.engine.managers.{kind}_manager")
    directory = ff.tmp / ("graphs" if kind == "graph" else "subgraphs")
    for name in ("example", "loose"):
        (directory / (name + suffix)).write_text(json.dumps({
            "metadata": {}, "nodes": {}, "connections": []}))
    organizer.set_category(kind, "example" + suffix, "Examples")
    dpg.add_child_window(tag=f"{kind}_manager_panel", parent=ui.root)
    rebuild = getattr(module, f"rebuild_{kind}_manager_panel")
    rebuild()
    content = f"{kind}_manager_content"
    header = ui.find("Examples", content, "mvCollapsingHeader")
    button = ui.find("example", header)
    assert dpg.get_item_user_data(button) == "example" + suffix
    assert dpg.get_item_user_data(ui.find("loose", content)) == "loose" + suffix
    ui.invoke(button)
    assert not dpg.does_item_exist(f"{kind}_category")
    labels = [dpg.get_item_label(item) for item in ui.widgets(f"{kind}_summary_window", "mvButton")]
    assert labels == ["Load", "Rename", "Delete"]
