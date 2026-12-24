from gui.engine.neditor import render
import dearpygui.dearpygui as dpg
import pytest

from gui.engine.neditor import node as editor
from fireforge.state import state


pytestmark = pytest.mark.ui


def test_spawn_skips_existing_widget_ids_and_builds_parameter_controls(neditor):
    editor.spawn_node("crop")
    assert dpg.get_item_label("node_4") == "crop"
    assert dpg.get_value("node_4_width") == 512
    assert dpg.get_value("node_4_height") == 512


@pytest.mark.parametrize("selected", [("node_2",), ("node_1", "node_2")])
def test_delete_selection_removes_controls_and_incident_link_widgets(neditor, selected):
    links = {connection: render.get_link_tag(*connection) for connection in state.graph.connections}
    dpg.set_value("node_1_width", 37)
    neditor.select_nodes(*selected)

    editor.delete_selected_nodes()

    assert all(not dpg.does_item_exist(nid) for nid in selected)
    assert dpg.does_item_exist("node_3")
    assert all(not dpg.does_item_exist(tag) for tag in links.values())
    assert state.graph.connections == []



def test_delete_without_selection_preserves_native_widgets(neditor):
    before = dpg.get_alias_id("node_1")
    editor.delete_selected_nodes()
    assert dpg.get_alias_id("node_1") == before


@pytest.mark.parametrize("is_subgraph", [False, True])
def test_clear_editor_removes_node_controls_and_links_and_preserves_mode(neditor, is_subgraph):
    state.graph.is_subgraph = is_subgraph
    tags = [render.get_link_tag(*connection) for connection in state.graph.connections]
    editor.clear_graph()
    assert state.graph.is_subgraph is is_subgraph
    assert not dpg.does_item_exist("node_1_width")
    assert all(not dpg.does_item_exist(tag) for tag in tags)
    assert state.graph.connections == []
    assert state.node_pos == {}



def test_api_and_editor_changes_share_worker_and_keep_widgets_on_ui(neditor, monkeypatch):
    import threading
    from fireforge.graph.graph import Graph
    from fireforge.state import state_manager

    from fireforge.api import dispatch
    caller = threading.get_ident()
    worker = state_manager(threading.get_ident)()
    mutations, widgets = [], []
    add = Graph.add
    node_widget = dpg.node

    def tracked_add(*args, **kwargs):
        mutations.append(threading.get_ident())
        return add(*args, **kwargs)

    def tracked_widget(*args, **kwargs):
        widgets.append(threading.get_ident())
        return node_widget(*args, **kwargs)

    monkeypatch.setattr(Graph, "add", tracked_add)
    monkeypatch.setattr(dpg, "node", tracked_widget)
    dispatch('graph.node.add', {'node_id': 'api_node', 'node_type': 'crop'})
    editor.spawn_node("crop")
    assert mutations == [worker, worker]
    assert widgets and set(widgets) == {caller}
    assert worker != caller


def test_editor_can_rebuild_after_api_loaded_graph(neditor, ff):
    import json

    from fireforge.api import dispatch
    neditor.select_nodes("node_1")
    dpg.set_value("node_1_width", 999)
    obsolete_widget = dpg.get_alias_id("node_1_width")
    (ff.tmp / "graphs" / "replacement.ffg").write_text(json.dumps({
        "metadata": {"projtype": "fireforge.graph"},
        "nodes": {"node_1": {"type": "crop", "params": {"width": 81}}},
        "connections": [], "node_pos": {"node_1": [20, 30]},
    }))
    dispatch('project.open', {'root': 'graphs', 'path': 'replacement.ffg'})
    render.rebuild_node_editor(flush=False)
    assert not dpg.does_item_exist(obsolete_widget)
    assert not neditor.inputs.nodes
    assert "node_1" in state.graph.nodes
    assert dpg.get_value("node_1_width") == 81
