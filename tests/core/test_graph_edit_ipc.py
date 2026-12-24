import threading
from concurrent.futures import ThreadPoolExecutor

import dearpygui.dearpygui as dpg
import numpy as np
import pytest

from fireforge.api import transport
from fireforge.api.handlers import graph as graph_handlers
from fireforge.api.client import graph, project
from fireforge.state import state, state_manager


pytestmark = pytest.mark.core


def test_insert_preserves_existing_objects_and_remaps_only_internal_connections(connection):
    graph.add_node("node_8", "crop", {"width": 81})
    graph.set_position("node_8", 12, 24)
    before = graph.read()

    @state_manager
    def original_node():
        return state.graph.nodes["node_8"]

    original = original_node()
    result = graph.insert({"a": {"type": "crop", "parameters": {"width": 73}},
                           "b": {"type": "output_img"}},
                          [["a", "img", "b", "img"]], {"a": [10, 20]}, [100, 200])
    assert result["node_ids"] == {"a": "node_9", "b": "node_10"}
    after = graph.read()
    assert after["nodes"]["node_8"] == before["nodes"]["node_8"]
    assert original_node() is original
    assert after["positions"] == {"node_8": [12, 24], "node_9": [110, 220]}
    assert after["connections"] == [["node_9", "img", "node_10", "img"]]
    assert after["nodes"]["node_9"]["parameters"]["width"] == 73
    again = graph.insert({"a": {"type": "crop"}})
    assert again == {"node_ids": {"a": "node_11"}}
    assert original_node() is original


@pytest.mark.parametrize("payload", [
    {"nodes": {"a": {"type": "missing"}}},
    {"nodes": {"a": {"type": "crop"}}, "connections": [["a", "bad", "a", "img"]]},
    {"nodes": {"a": {"type": "crop"}}, "connections": [["a", "img", "external", "img"]]},
    {"nodes": {"a": {"type": "crop"}}, "positions": {"a": ["bad", 2]}},
])
def test_invalid_insert_leaves_graph_and_allocation_unchanged(connection, payload):
    before = graph.read()
    with pytest.raises(RuntimeError):
        graph.insert(**payload)
    assert graph.read() == before
    assert graph.add_node(None, "crop") == {"node_id": "node_1"}
    graph.remove_node("node_1")
    assert graph.add_node(None, "crop") == {"node_id": "node_1"}


def test_bulk_removal_cleans_connections_and_allows_id_reuse(connection):
    graph.add_node("node_8", "crop")
    graph.add_node("node_9", "output_img")
    graph.connect("node_8", "img", "node_9", "img")
    graph.remove_nodes(["node_8", "node_9"])
    assert graph.read()["nodes"] == {}
    assert graph.read()["connections"] == []
    assert graph.add_node(None, "crop")["node_id"] == "node_1"


def test_concurrent_creations_are_serialized_and_allocate_distinct_ids(connection):
    with ThreadPoolExecutor(max_workers=2) as requests:
        results = [requests.submit(graph.add_node, None, "crop") for attempt in range(2)]
        created = [result.result()["node_id"] for result in results]
    assert set(created) == {"node_1", "node_2"}
    assert set(graph.read()["nodes"]) == set(created)


def test_gui_creates_copies_pastes_and_deletes_over_ipc(connection, monkeypatch):
    from gui.engine.neditor import node, render

    monkeypatch.setattr(dpg, "get_selected_nodes", lambda tag: [dpg.get_alias_id("node_1")])
    monkeypatch.setattr(dpg, "get_mouse_pos", lambda: (400, 240))
    dpg.create_context()
    try:
        with dpg.window():
            dpg.add_node_editor(tag="node_editor_interface")
        render.rebuild_node_editor()
        node.spawn_node("crop")
        dpg.set_value("node_1_width", 77)
        dpg.set_item_pos("node_1", [50, 60])
        node.spawn_node("output_img")
        assert graph.read()["nodes"]["node_1"]["parameters"]["width"] == 77
        node.copy_selected_nodes()
        node.paste_cache()
        pasted = graph.read()
        assert len(pasted["nodes"]) == 3
        assert pasted["positions"]["node_3"] == [250, 180]
        monkeypatch.setattr(dpg, "get_selected_nodes", lambda tag: [dpg.get_alias_id("node_3")])
        node.delete_selected_nodes()
        assert len(graph.read()["nodes"]) == 2
        node.paste_cache()
        assert set(graph.read()["nodes"]) == {"node_1", "node_2", "node_3"}
        displayed_width = dpg.get_value("node_1_width")
        graph.set_parameters("node_1", {"width": 88})
        node.spawn_node("crop")
        assert len(graph.read()["nodes"]) == 4
        assert dpg.get_value("node_1_width") == displayed_width
        assert graph.read()["nodes"]["node_1"]["parameters"]["width"] == displayed_width
    finally:
        dpg.destroy_context()


def test_gui_startup_and_project_controls_use_the_daemon(connection, monkeypatch, tmp_path):
    from fireforge.ipc.client import FireForgeClient
    from gui import constants as gui_constants
    from gui.engine.neditor import node, render
    from gui.filesystem import save
    from gui.init import init

    monkeypatch.setattr(gui_constants, "CONSOLE_GUI_LOG", tmp_path / "console.log")
    monkeypatch.setattr(dpg, "get_viewport_client_width", lambda: 1200)
    monkeypatch.setattr(dpg, "get_viewport_client_height", lambda: 800)
    monkeypatch.setattr(dpg, "set_viewport_title", lambda title: None)
    monkeypatch.setattr(dpg, "set_primary_window", lambda *args: None)
    dpg.create_context()
    try:
        init(FireForgeClient(*connection))
        node.spawn_node("crop")
        save.save_as_cb("stored")
        assert graph.read()["name"] == "stored"
        save.new_cb()
        assert graph.read()["nodes"] == {}
        project.open("stored")
        render.rebuild_node_editor(flush=False)
        assert dpg.does_item_exist("node_1")
    finally:
        dpg.destroy_context()


@pytest.mark.parametrize("filename, shape, complex_values", [
    ("image.npy", (3, 4), False),
    ("image.npy", (2, 3, 4), True),
    ("kspace.npy", (2, 1, 3, 4), True),
])
def test_debug_slices_are_prepared_locally_without_requests(ff, monkeypatch, filename, shape, complex_values):
    from gui.engine.tools.debug import debugviewer

    values = np.arange(np.prod(shape), dtype=np.float32).reshape(shape) + 1
    if complex_values:
        values = values * (1 + 2j)
    path = ff.tmp / filename
    np.save(path, values)
    messages = []
    monkeypatch.setattr(debugviewer, "log", lambda *args: messages.append(args))

    def reject_request(*args):
        pytest.fail("Preparing local slices must not make a server request")

    monkeypatch.setattr(transport, "sender", reject_request)
    slices = debugviewer.extract_data(path)
    expected = np.log1p(np.abs(values) + 1e-8) if "kspace" in filename else np.abs(values)
    np.testing.assert_allclose(np.stack(slices), expected.reshape(-1, *shape[-2:]))
    np.testing.assert_array_equal(np.load(path, allow_pickle=False), values)
    if len(shape) > 3:
        assert any("(2, 1)" in message[0] for message in messages)


def test_debug_capture_metadata_uses_ipc_and_arrays_stay_local(connection, ff, monkeypatch):
    from gui.engine.tools.debug import debugtool, debugviewer

    folder = ff.tmp / "debug" / "capture"
    nested = folder / "nested"
    nested.mkdir(parents=True)
    values = np.ones((2, 3, 4), dtype=np.complex64) * (1 + 2j)
    np.save(folder / "kspace.npy", values)
    with (nested / "kspace.NPY").open("wb") as output:
        np.save(output, values)

    send = transport.sender
    operations = []

    def request(operation, arguments):
        assert operation != "file.read", "Image bytes must not be transferred over TCP"
        operations.append(operation)
        return send(operation, arguments)

    monkeypatch.setattr(transport, "sender", request)
    monkeypatch.setattr(dpg, "get_viewport_client_width", lambda: 1200)
    monkeypatch.setattr(dpg, "get_viewport_client_height", lambda: 800)
    rendered = threading.Event()
    images = []

    def render(slices, title, cancel_event):
        images.extend(slices)
        rendered.set()

    monkeypatch.setattr(debugviewer, "render_to_dpg", render)
    dpg.create_context()
    try:
        debugviewer.open_debugviewer()
        assert dpg.get_item_configuration("capture_selector")["items"] == ["kspace.npy", "nested/kspace.NPY"]
        dpg.set_value("capture_selector", "nested/kspace.NPY")
        debugviewer.open_debugviewer_img(None, None, None)
        assert rendered.wait(5)
        np.testing.assert_allclose(np.stack(images), np.log1p(np.abs(values) + 1e-8))
        assert "file.list" in operations and "file.stat" in operations

        debugtool.open_debugtool()
        dpg.set_value("debug_capture_selector", "capture")
        debugtool.rebuild_debugtool()
        texts = [dpg.get_value(item) for item in dpg.get_all_items()
                 if dpg.get_item_type(item).endswith("::mvText")]
        assert "Capture folder found - 2 array file(s)" in texts
        debugtool.on_rmv_debug_folder(None, None, "capture")
        assert not folder.exists()
        assert "file.delete" in operations
    finally:
        debugviewer.close_debugviewer()
        debugtool.close_debugtool()
        dpg.destroy_context()


@pytest.mark.parametrize("transition", ["new", "open", "clear"])
def test_project_transitions_discard_obsolete_widgets(connection, ff, monkeypatch, transition):
    from gui.engine.neditor import node, render
    from gui.filesystem import load, save
    from gui import constants

    monkeypatch.setattr(constants, "CONSOLE_GUI_LOG", ff.tmp / "gui-console.log")
    monkeypatch.setattr(save, "rebuild_ui", render.rebuild_node_editor)
    monkeypatch.setattr(load, "rebuild_ui", render.rebuild_node_editor)
    project.new("stored")
    graph.add_node("node_1", "crop", {"width": 73})
    project.save()
    dpg.create_context()
    try:
        with dpg.window():
            dpg.add_node_editor(tag="node_editor_interface")
        render.rebuild_node_editor(flush=False)
        obsolete_widget = dpg.get_alias_id("node_1_width")
        dpg.set_value("node_1_width", 99)
        dpg.set_item_pos("node_1", [999, 999])
        if transition == "new":
            save.new_cb()
        elif transition == "open":
            obsolete_widgets = []
            load.open_project("stored.ffg", root="graphs",
                              on_close=lambda: obsolete_widgets.append(dpg.does_item_exist(obsolete_widget)))
            assert obsolete_widgets == [False]
        else:
            node.clear_graph()
        assert not dpg.does_item_exist(obsolete_widget)
        if transition == "open":
            assert dpg.get_value("node_1_width") == 73
            assert graph.read()["nodes"]["node_1"]["parameters"]["width"] == 73
        else:
            assert graph.read()["nodes"] == {}
            node.spawn_node("crop")
            assert dpg.get_value("node_1_width") != 99
        render.refresh_node_params()
        render.refresh_node_pos()
        assert graph.read()["nodes"]["node_1"]["parameters"]["width"] != 99
        assert graph.read()["positions"]["node_1"] != [999, 999]

        render.flush_internal_node_registry()
        assert not dpg.does_item_exist("node_1_width")
        before = graph.read()
        render.refresh_node_params()
        render.refresh_node_pos()
        assert graph.read() == before
    finally:
        dpg.destroy_context()



def test_clipboard_survives_project_changes_without_backend_storage(connection, monkeypatch):
    from gui.engine.neditor import clipboard

    monkeypatch.setattr(clipboard, "clipboard", None)
    graph.add_node("source", "crop", {"width": 73})
    clipboard.copy_nodes(graph.read(), {"source"})
    graph.set_parameters("source", {"width": 99})
    project.new("destination")
    assert clipboard.has_nodes()
    pasted = clipboard.paste_nodes([400, 200])
    assert pasted == ["node_1"]
    assert graph.read()["nodes"]["node_1"]["parameters"]["width"] == 73
    assert clipboard.clipboard["nodes"]["source"]["parameters"]["width"] == 73



def test_bulk_node_updates_preserve_other_nodes_and_single_node_calls(connection):
    for nid in ("first", "second", "untouched"):
        graph.add_node(nid, "crop")
    before = graph.read()
    parameters = graph.set_parameters_batch({"first": {"width": 71}, "second": {"height": 82}})
    positions = graph.set_positions({"first": [10, 20], "second": [-30, 40]})
    assert parameters["first"]["width"] == 71
    assert parameters["second"]["height"] == 82
    assert positions == {"first": [10.0, 20.0], "second": [-30.0, 40.0]}
    current = graph.read()
    assert current["nodes"]["first"]["parameters"] == parameters["first"]
    assert current["nodes"]["second"]["parameters"] == parameters["second"]
    assert current["positions"] == positions
    assert current["nodes"]["untouched"] == before["nodes"]["untouched"]
    assert graph.set_parameters("untouched", {"width": 93})["width"] == 93
    assert graph.set_position("untouched", 50, 60) == [50.0, 60.0]


@pytest.mark.parametrize("operation, updates, error", [
    (graph.set_parameters_batch, {"first": {"width": 71}, "missing": {"width": 82}}, "KeyError"),
    (graph.set_parameters_batch, {"first": {"width": 71}, "second": {"unknown": 82}}, "Unknown parameter"),
    (graph.set_positions, {"first": [10, 20], "missing": [30, 40]}, "KeyError"),
    (graph.set_positions, {"first": [10, 20], "second": ["invalid", 40]}, "ValueError"),
    (graph.set_positions, {"first": [10, 20], "second": [30]}, "TypeError"),
])
def test_bulk_updates_keep_existing_per_node_failure_behavior(connection, operation, updates, error):
    graph.add_node("first", "crop")
    graph.add_node("second", "crop")
    before = graph.read()
    with pytest.raises(RuntimeError, match=error):
        operation(updates)
    current = graph.read()
    assert current["nodes"]["second"] == before["nodes"]["second"]
    assert "second" not in current["positions"]
    if operation is graph.set_parameters_batch:
        assert current["nodes"]["first"]["parameters"]["width"] == 71
    else:
        assert current["positions"]["first"] == [10.0, 20.0]


def test_empty_bulk_updates_are_noops(connection):
    before = graph.read()
    assert graph.set_parameters_batch({}) == {}
    assert graph.set_positions({}) == {}
    assert graph.read() == before


def test_bulk_setters_execute_together_on_state_worker(connection, monkeypatch):
    graph.add_node("first", "crop")
    graph.add_node("second", "crop")
    worker = state_manager(threading.get_ident)()
    observed = []
    original_parameters = graph_handlers.set_parameters
    original_position = graph_handlers.set_position

    def record_parameters(*args):
        observed.append(threading.get_ident())
        return original_parameters(*args)

    def record_position(*args):
        observed.append(threading.get_ident())
        return original_position(*args)

    monkeypatch.setattr(graph_handlers, "set_parameters", record_parameters)
    monkeypatch.setattr(graph_handlers, "set_position", record_position)
    graph.set_parameters_batch({"first": {"width": 71}, "second": {"width": 82}})
    graph.set_positions({"first": [10, 20], "second": [30, 40]})
    assert observed == [worker] * 4
    assert worker != threading.get_ident()


@pytest.mark.parametrize("count", [1, 20])
def test_editor_rebuild_uses_two_bulk_writes_independent_of_node_count(connection, monkeypatch, count):
    from gui.engine.neditor import render

    graph.insert({str(index): {"type": "crop"} for index in range(count)})
    dpg.create_context()
    try:
        with dpg.window():
            dpg.add_node_editor(tag="node_editor_interface")
        render.rebuild_node_editor(flush=False)
        for index in range(count):
            nid = f"node_{index + 1}"
            dpg.set_value(nid + "_width", 71 + index)
            dpg.set_item_pos(nid, [10 * index, 20 * index])
        send = transport.sender
        operations = []

        def request(operation, arguments):
            operations.append(operation)
            return send(operation, arguments)

        monkeypatch.setattr(transport, "sender", request)
        render.rebuild_node_editor()
        assert operations == ["graph.nodes.set_positions", "graph.read",
                              "graph.nodes.set_parameters", "graph.read", "registry.read"]
        current = graph.read()
        for index in range(count):
            nid = f"node_{index + 1}"
            assert current["nodes"][nid]["parameters"]["width"] == 71 + index
            assert current["positions"][nid] == [10.0 * index, 20.0 * index]
            assert dpg.get_value(nid + "_width") == 71 + index
    finally:
        dpg.destroy_context()
