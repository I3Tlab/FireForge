import queue
from types import SimpleNamespace

import dearpygui.dearpygui as dpg
import pytest

from fireforge.api import client as api
from gui.engine.neditor import render
from gui import constants as gui_constants
from gui.engine.console import console
from gui.engine.neditor import node as editor
from gui.engine.neditor import clipboard
from fireforge.state import State, state


@pytest.fixture(autouse=True)
def ui(connection, ff, monkeypatch):
    monkeypatch.setattr(gui_constants, "USR", str(ff.tmp / "gui_usr"))
    monkeypatch.setattr(gui_constants, "ORGANIZER_CONFIG_DIR", str(ff.tmp / "gui_usr" / "organizers"))
    for name, filename in (("GRAPH_ORGANIZER_CONFIG", "graph_organizer.json"),
                           ("SUBGRAPH_ORGANIZER_CONFIG", "subgraph_organizer.json"),
                           ("COMPILED_SUBGRAPH_ORGANIZER_CONFIG", "compiled_subgraph_organizer.json")):
        monkeypatch.setattr(gui_constants, name, str(ff.tmp / "gui_usr" / "organizers" / filename))
    monkeypatch.setattr(gui_constants, "CONSOLE_GUI_LOG", ff.tmp / "gui_usr" / "logs" / "console_gui_output.log")
    for name, value in vars(State()).items():
        monkeypatch.setattr(state, name, value)
    api.project.new()
    monkeypatch.setattr(clipboard, "clipboard", None)
    monkeypatch.setattr(console, "console_messages", [])
    monkeypatch.setattr(console, "message_queue", queue.SimpleQueue())
    monkeypatch.setattr(console, "scroll_pending", False)
    monkeypatch.setattr(console, "scroll_last_max", None)

    inputs = SimpleNamespace(nodes=[], links=[], mouse=(400, 240), keys=set(), focused=0)
    monkeypatch.setattr(dpg, "get_selected_nodes", lambda *args: inputs.nodes)
    monkeypatch.setattr(dpg, "clear_selected_nodes", lambda *args: inputs.nodes.clear())
    monkeypatch.setattr(dpg, "clear_selected_links", lambda *args: inputs.links.clear())
    monkeypatch.setattr(dpg, "get_selected_links", lambda *args: inputs.links)
    monkeypatch.setattr(dpg, "get_mouse_pos", lambda **kwargs: inputs.mouse)
    monkeypatch.setattr(dpg, "is_key_down", lambda key: key in inputs.keys)
    monkeypatch.setattr(dpg, "get_focused_item", lambda: inputs.focused)
    monkeypatch.setattr(dpg, "set_viewport_title", lambda *args: None)
    monkeypatch.setattr(dpg, "set_primary_window", lambda *args: None)
    monkeypatch.setattr(dpg, "get_viewport_client_width", lambda: 1280)
    monkeypatch.setattr(dpg, "get_viewport_client_height", lambda: 900)

    def widgets(parent="ui_test_root", kind=None):
        found = []
        for children in dpg.get_item_children(parent).values():
            for child in children:
                if kind is None or dpg.get_item_type(child).endswith("::" + kind):
                    found.append(child)
                found.extend(widgets(child, kind))
        return found

    def texts(parent="ui_test_root"):
        return [dpg.get_value(item) for item in widgets(parent, "mvText")]

    def find(label, parent="ui_test_root", kind="mvButton"):
        matches = [item for item in widgets(parent, kind) if dpg.get_item_label(item) == label]
        assert len(matches) == 1, f"Expected one {kind} labelled {label!r}, found {len(matches)}"
        return matches[0]

    def invoke(item, app_data=None):
        callback = dpg.get_item_callback(item)
        assert callback is not None, f"No callback registered for {item!r}"
        dpg.run_callbacks([(callback, item, app_data, dpg.get_item_user_data(item))])

    def select_nodes(*aliases):
        inputs.nodes = [dpg.get_alias_id(alias) for alias in aliases]

    def select_links(*connections):
        inputs.links = [dpg.get_alias_id(render.get_link_tag(*connection)) for connection in connections]

    dpg.create_context()
    try:
        with dpg.window(tag="ui_test_root"):
            yield SimpleNamespace(
                root="ui_test_root", state=state, inputs=inputs, widgets=widgets,
                texts=texts, find=find, invoke=invoke,
                select_nodes=select_nodes, select_links=select_links,
            )
    finally:
        dpg.destroy_context()


@pytest.fixture
def neditor(ui):
    for nid, kind in (("node_1", "crop"), ("node_2", "auto_scale"), ("node_3", "output_img")):
        api.graph.add_node(nid, kind)
    api.graph.connect("node_1", "img", "node_2", "img")
    api.graph.connect("node_2", "img", "node_3", "img")
    for nid, x in (("node_1", 100), ("node_2", 300), ("node_3", 500)):
        api.graph.set_position(nid, x, 100)
    dpg.add_node_editor(parent=ui.root, tag="node_editor_interface",
                        callback=editor.on_link, delink_callback=editor.on_delink)
    render.rebuild_node_editor()
    return ui
