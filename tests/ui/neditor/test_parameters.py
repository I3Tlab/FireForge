from gui.engine.neditor import render
import dearpygui.dearpygui as dpg
import pytest

from gui.engine.neditor import node as editor
from fireforge.nodelib.node import Node
from fireforge.nodelib.registry import REGISTRY
from fireforge.nodelib.param import Field, ParamMap
from fireforge.state import state


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("field, edited, widget", [
    (Field("setting", "int", 3), 11, "mvInputInt"),
    (Field("setting", "float", 0.5), 1.25, "mvInputDouble"),
    (Field("setting", "bool", True), False, "mvCheckbox"),
    (Field("setting", "choice", "first", options=["first", "second"]), "second", "mvCombo"),
    (Field("setting", "str", "start"), "edited", "mvInputText"),
    (Field("setting", "path", "old.h5"), "new.h5", "mvInputText"),
])
def test_parameter_schema_creates_editable_control_and_updates_node(neditor, monkeypatch, field, edited, widget):
    custom = type("EditableNode", (Node,), {"NAME": "editable", "PARAMS": ParamMap(field)})
    monkeypatch.setitem(REGISTRY, "editable", custom)
    state.graph.add("editable", "editable")
    render.rebuild_node_editor()
    assert dpg.get_item_type("editable_setting").endswith("::" + widget)
    assert dpg.get_value("editable_setting") == field.default
    if field.options is not None:
        assert dpg.get_item_configuration("editable_setting")["items"] == list(field.options)

    dpg.set_value("editable_setting", edited)
    render.refresh_node_params()
    assert state.graph.nodes["editable"].setting == edited


def test_editor_rebuild_preserves_unsaved_parameter_widget_values(neditor):
    dpg.set_value("node_1_width", 73)
    render.rebuild_node_editor()
    assert dpg.get_value("node_1_width") == 73
    assert state.graph.nodes["node_1"].width == 73


def test_flushing_widgets_writes_displayed_values_to_backend(neditor):
    from fireforge.api import dispatch

    dpg.set_value("node_1_width", 73)
    render.refresh_node_params()
    dispatch("graph.node.set_parameters", {"node_id": "node_1", "params": {"width": 81}})
    render.refresh_node_params()
    assert state.graph.nodes["node_1"].width == 73
    render.rebuild_node_editor()
    assert dpg.get_value("node_1_width") == 73


def test_same_parameter_names_on_multiple_nodes_update_correct_instances(neditor):
    editor.spawn_node("crop")
    dpg.set_value("node_1_width", 73)
    dpg.set_value("node_4_width", 29)
    render.refresh_node_params()
    assert state.graph.nodes["node_1"].width == 73
    assert state.graph.nodes["node_4"].width == 29


@pytest.mark.parametrize("kind, present, absent", [
    ("input_recon", "node_4_out_kspace", "node_4_in_kspace"),
    ("output_img", "node_4_in_img", "node_4_out_img"),
])
def test_io_nodes_create_only_the_appropriate_port_attributes(neditor, kind, present, absent):
    editor.spawn_node(kind)
    assert dpg.does_item_exist(present)
    assert not dpg.does_item_exist(absent)
