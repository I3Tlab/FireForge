from gui.engine.neditor import clipboard
from gui.engine.neditor import render
import dearpygui.dearpygui as dpg
import pytest

from gui.engine.neditor import node as editor
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.fixture
def copied(neditor):
    dpg.set_value("node_1_width", 37)
    dpg.set_value("node_2_low_pct", 4)
    neditor.select_nodes("node_1", "node_2")
    editor.copy_selected_nodes()
    return neditor


def pasted_by_name(original):
    return {node.NAME: nid for nid, node in state.graph.nodes.items() if nid not in original}


def test_copy_reads_unsaved_widget_values_and_only_selected_internal_links(copied):
    cache = clipboard.clipboard
    assert cache["nodes"]["node_1"]["parameters"]["width"] == 37
    assert cache["nodes"]["node_2"]["parameters"]["low_pct"] == 4
    assert set(cache["nodes"]) == {"node_1", "node_2"}
    assert cache["connections"] == [["node_1", "img", "node_2", "img"]]


def test_paste_builds_independent_widgets_and_remaps_internal_links(copied):
    original = set(state.graph.nodes)
    editor.paste_cache()
    pasted = pasted_by_name(original)
    assert set(pasted) == {"crop", "auto_scale"}
    crop, scale = pasted["crop"], pasted["auto_scale"]
    assert dpg.get_value(f"{crop}_width") == 37
    assert dpg.get_value(f"{scale}_low_pct") == 4
    connection = (crop, "img", scale, "img")
    assert dpg.does_item_exist(render.get_link_tag(*connection))
    assert not any((src in original) != (dst in original) for src, _, dst, _ in state.graph.connections)
    dpg.set_value(f"{crop}_width", 11)
    render.refresh_node_params()
    assert dpg.get_value("node_1_width") == 37
    assert clipboard.clipboard["nodes"]["node_1"]["parameters"]["width"] == 37


def test_repeated_paste_creates_separate_widget_and_connection_sets(copied):
    original = set(state.graph.nodes)
    editor.paste_cache()
    first = set(state.graph.nodes) - original
    editor.paste_cache()
    second = set(state.graph.nodes) - original - first
    assert len(first) == len(second) == 2
    assert all(dpg.does_item_exist(nid) for nid in first | second)
    assert len(state.graph.connections) == 4


def test_paste_uses_copied_values_after_source_widgets_are_edited(copied):
    original = set(state.graph.nodes)
    dpg.set_value("node_1_width", 99)
    editor.paste_cache()
    crop = pasted_by_name(original)["crop"]
    assert dpg.get_value("node_1_width") == 99
    assert dpg.get_value(f"{crop}_width") == 37


def test_paste_survives_deletion_of_copied_source_nodes(copied):
    editor.delete_selected_nodes()
    original = set(state.graph.nodes)
    editor.paste_cache()
    pasted = pasted_by_name(original)
    assert not dpg.does_item_exist("node_1")
    assert not dpg.does_item_exist("node_2")
    assert dpg.get_value(f"{pasted['crop']}_width") == 37
    assert dpg.does_item_exist(f"{pasted['auto_scale']}_in_img")


def test_copy_without_selection_preserves_previous_clipboard(copied):
    previous = clipboard.clipboard
    copied.select_nodes()
    editor.copy_selected_nodes()
    assert clipboard.clipboard is previous


def test_paste_with_empty_clipboard_preserves_widgets(neditor):
    before = dpg.get_alias_id("node_1")
    editor.paste_cache()
    assert dpg.get_alias_id("node_1") == before
