import json
from pathlib import Path
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import pytest

from fireforge.api import client as api, transport
from gui import constants
from gui.engine.managers import graph_manager, subgraph_manager
from gui.filesystem import organizer


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("kind", ["graph", "subgraph", "compiled_subgraph"])
def test_organization_is_local_and_survives_reopening(ui, monkeypatch, kind):
    monkeypatch.setattr(transport, "sender", Mock(side_effect=AssertionError("Organization must not send requests")))
    path = Path(organizer.config_path(kind))
    assert path.parent == Path(constants.USR) / "organizers"
    assert organizer.read_config(kind) == {"sections": [], "assignments": {}}
    assert not path.exists()
    organizer.add_section(kind, "First")
    organizer.add_section(kind, "Second")
    organizer.set_category(kind, "example", "First")
    for new in ("", "  ", "Second"):
        with pytest.raises(ValueError):
            organizer.rename_section(kind, "First", new)
    organizer.rename_section(kind, "First", "  Renamed  ")
    assert json.loads(path.read_text()) == {
        "sections": ["Renamed", "Second"], "assignments": {"example": "Renamed"}}
    organizer.set_category(kind, "example", "Second")
    assert organizer.get_sections(kind) == ["Renamed", "Second"]
    organizer.delete_section(kind, "Second")
    assert organizer.get_category(kind, "example") is None
    assert organizer.get_sections(kind) == ["Renamed"]


@pytest.mark.parametrize("is_subgraph, suffix", [(False, ".ffg"), (True, ".ffsg")])
def test_gui_rename_and_delete_update_local_assignments(ui, is_subgraph, suffix):
    kind = "subgraph" if is_subgraph else "graph"
    api.project.new("example", is_subgraph)
    api.project.save()
    api.project.new()
    organizer.set_category(kind, "example" + suffix, "Examples")
    manager = subgraph_manager if is_subgraph else graph_manager
    dpg.add_group(parent=ui.root, tag=kind + "_manager_panel")
    if is_subgraph:
        manager.open_rename_subgraphfile_popup(None, None, "example")
        dpg.set_value("new_subgraphname", "renamed")
        manager.on_rename_subgraphfile(None, None, "example")
    else:
        manager.open_rename_graph_file_popup(None, None, "example")
        dpg.set_value("new_graph_name", "renamed")
        manager.on_rename_graph_file(None, None, "example")
    assert organizer.get_category(kind, "renamed" + suffix) == "Examples"
    assert organizer.get_category(kind, "example" + suffix) is None
    assert "category" not in api.file.read_json("subgraphs" if is_subgraph else "graphs", "renamed" + suffix)["metadata"]
    if is_subgraph:
        manager.on_delete_subgraphfile(None, None, "renamed")
    else:
        manager.on_delete_graph_file(None, None, "renamed")
    assert organizer.read_config(kind) == {"sections": ["Examples"], "assignments": {}}


def test_compilation_and_registry_refresh_leave_gui_preferences_untouched(ui, subgraph):
    api.project.new("organized_compiled", is_subgraph=True)
    for nid, node in subgraph.nodes.items():
        api.graph.add_node(nid, node.NAME, node.get_params())
    for connection in subgraph.connections:
        api.graph.connect(*connection)
    api.project.compile_project(class_name="OrganizedCompiled")
    organizer.set_category("compiled_subgraph", "organized_compiled", "Recon")
    path = Path(organizer.config_path("compiled_subgraph"))
    before = path.read_bytes()
    api.project.compile_project(class_name="OrganizedCompiled")
    api.registry.refresh()
    assert path.read_bytes() == before
    nodes = api.registry.read()
    registered = {name: name for name, node in nodes.items() if node["is_subgraph"]}
    assert organizer.group_items("compiled_subgraph", registered)[0] == {"Recon": ["organized_compiled"]}
