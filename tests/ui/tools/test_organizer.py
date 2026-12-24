from fireforge.nodelib.node import Node
import json

import dearpygui.dearpygui as dpg
import pytest

from gui.engine.tools import organizer
from gui.filesystem import organizer as storage


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("kind, suffix", [("graph", ".ffg"), ("subgraph", ".ffsg")])
def test_organizer_add_section_drag_move_and_reopen(ui, ff, monkeypatch, kind, suffix):
    directory = ff.tmp / ("graphs" if kind == "graph" else "subgraphs")
    filename = "example" + suffix
    (directory / filename).write_text(json.dumps({"metadata": {}, "nodes": {}, "connections": []}))
    original = (directory / filename).read_bytes()
    organizer.open_organizer()
    assert [dpg.get_item_label(i) for i in ui.widgets("organizer_window", "mvTab")] == ["Graphs", "Subgraphs", "Compiled Subgraphs"]
    tab = f"organizer_{kind}_tab"
    dpg.set_value(f"organizer_{kind}_section_name", "Examples")
    ui.invoke(ui.find("Add Section", tab))
    header = ui.find("Examples", tab, "mvCollapsingHeader")
    button = ui.find("example", tab)
    payload = ui.widgets(button, "mvDragPayload")[0]
    assert dpg.get_item_configuration(payload)["payload_type"] == f"organizer_{kind}"
    dpg.run_callbacks([(dpg.get_item_drop_callback(header), header, filename, None)])
    assert storage.get_category(kind, filename) == "Examples"
    ui.find("example", ui.find("Examples", tab, "mvCollapsingHeader"))
    dpg.set_value(f"organizer_{kind}_section_name", "Archive")
    ui.invoke(ui.find("Add Section", tab))
    organizer.on_drop_graph(None, filename, None, target=(kind, "Archive"))
    assert storage.get_category(kind, filename) == "Archive"
    organizer.on_drop_graph(None, filename, None, target=(kind, ""))
    assert storage.get_category(kind, filename) is None
    organizer.open_organizer()
    ui.find("Examples", tab, "mvCollapsingHeader")
    assert storage.get_sections(kind) == ["Archive", "Examples"]

    # Section controls update GUI preferences and survive reopening.
    organizer.on_drop_graph(None, filename, None, target=(kind, "Examples"))
    header = ui.find("Examples", tab, "mvCollapsingHeader")
    name_input = ui.widgets(header, "mvInputText")[0]
    dpg.set_value(name_input, "Renamed")
    ui.invoke(ui.find("Rename", header))
    assert storage.get_category(kind, filename) == "Renamed"
    assert storage.get_sections(kind) == ["Archive", "Renamed"]
    header = ui.find("Renamed", tab, "mvCollapsingHeader")
    ui.invoke(ui.find("Delete", header))
    assert storage.get_category(kind, filename) is None
    assert (directory / filename).exists()
    organizer.open_organizer()
    assert storage.get_sections(kind) == ["Archive"]
    header = ui.find("Archive", tab, "mvCollapsingHeader")
    ui.invoke(ui.find("Delete", header))
    assert storage.get_sections(kind) == []
    assert (directory / filename).read_bytes() == original


def test_compiled_organizer_drag_rename_delete_refreshes_palette(ui, ff, monkeypatch):
    from gui.engine.neditor import pallete
    from fireforge.nodelib.registry import REGISTRY
    node = type("CompiledExample", (Node,), {"NAME": "compiled_example", "SUBGRAPH": True})
    monkeypatch.setitem(REGISTRY, node.NAME, node)
    with dpg.child_window(tag="pallete_panel", parent=ui.root):
        dpg.add_input_text(tag="pallete_search")
    pallete.rebuild_pallete()
    organizer.open_organizer()
    tab = "organizer_compiled_subgraph_tab"
    dpg.set_value("organizer_compiled_subgraph_section_name", "Recon")
    ui.invoke(ui.find("Add Section", tab))
    header = ui.find("Recon", tab, "mvCollapsingHeader")
    ui.find("CompiledExample", tab)
    dpg.run_callbacks([(dpg.get_item_drop_callback(header), header, node.NAME, None)])
    palette_section = ui.find("Recon", "sg_pallete_content", "mvCollapsingHeader")
    assert dpg.get_item_user_data(ui.find("CompiledExample", palette_section)) == node.NAME
    header = ui.find("Recon", tab, "mvCollapsingHeader")
    dpg.set_value(ui.widgets(header, "mvInputText")[0], "Algorithms")
    ui.invoke(ui.find("Rename", header))
    ui.find("Algorithms", "sg_pallete_content", "mvCollapsingHeader")
    # Search keeps compiled sections separate even when names match built-in sections.
    storage.rename_section("compiled_subgraph", "Algorithms", "Input")
    dpg.set_value("pallete_search", "compiledexample")
    pallete.rebuild_pallete()
    ui.find("CompiledExample", "pallete_content")
    dpg.set_value("pallete_search", "")
    organizer.refresh_organizer("compiled_subgraph")
    header = ui.find("Input", tab, "mvCollapsingHeader")
    ui.invoke(ui.find("Delete", header))
    assert storage.get_category("compiled_subgraph", node.NAME) is None
    ui.find("CompiledExample", ui.find("Unorganized", "sg_pallete_content", "mvCollapsingHeader"))
