from gui.engine.neditor import render
import dearpygui.dearpygui as dpg
import pytest

from gui.engine.neditor import node as editor
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("selection_count", [0, 1, 2], ids=["none", "one", "all"])
def test_delete_selected_links_keeps_registry_and_widgets_consistent(neditor, selection_count):
    before = {connection: render.get_link_tag(*connection) for connection in state.graph.connections}
    selected = list(before)[:selection_count]
    neditor.select_links(*selected)

    editor.delete_selected_links()

    remaining = {connection: tag for connection, tag in before.items() if connection not in selected}
    assert {connection: render.get_link_tag(*connection) for connection in state.graph.connections} == remaining
    assert set(state.graph.connections) == set(remaining)
    assert all(dpg.does_item_exist(tag) for tag in remaining.values())
    assert all(not dpg.does_item_exist(before[connection]) for connection in selected)


@pytest.mark.parametrize("numeric_tags", [False, True], ids=["aliases", "native_ids"])
def test_editor_link_callback_resolves_widget_ports_and_creates_link(neditor, numeric_tags):
    editor.spawn_node("magnitude")
    ports = ("node_1_out_img", "node_4_in_array")
    if numeric_tags:
        ports = tuple(dpg.get_alias_id(port) for port in ports)

    neditor.invoke("node_editor_interface", ports)

    connection = ("node_1", "img", "node_4", "array")
    tag = render.get_link_tag(*connection)
    config = dpg.get_item_configuration(tag)
    assert dpg.get_item_alias(config["attr_1"]) == "node_1_out_img"
    assert dpg.get_item_alias(config["attr_2"]) == "node_4_in_array"


def test_delink_callback_removes_widget_and_connection(neditor):
    connection = state.graph.connections[0]
    tag = render.get_link_tag(*connection)
    editor.on_delink("node_editor_interface", dpg.get_alias_id(tag), None)
    assert not dpg.does_item_exist(tag)
    assert connection not in state.graph.connections
