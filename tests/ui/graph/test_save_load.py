from gui.engine.neditor import render
import json
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import pytest

from gui.engine import name
from gui.engine.neditor import node as editor
from gui.filesystem import load, save
from fireforge.state import state
from fireforge.server import server as server_backend
from fireforge.api.handlers import project as project_backend


pytestmark = pytest.mark.ui


@pytest.fixture
def project(neditor, monkeypatch):
    # Exercise real editor refresh and persistence; omit unrelated application panels.
    monkeypatch.setattr(save, "rebuild_ui", render.rebuild_node_editor)
    monkeypatch.setattr(load, "rebuild_ui", render.rebuild_node_editor)
    return neditor


@pytest.mark.parametrize("is_subgraph, suffix, directory", [
    (False, ".ffg", "graphs"), (True, ".ffsg", "subgraphs"),
])
def test_save_as_dialog_persists_current_widgets(project, ff, is_subgraph, suffix, directory):
    state.graph.is_subgraph = is_subgraph
    dpg.set_value("node_1_width", 73)
    dpg.set_item_pos("node_1", [210, 320])

    save.on_save_as()
    dpg.set_value(name.PROJECT_NAME_INPUT, "  edited" + suffix + "  ")
    project.invoke(project.find("Save", name.PROJECT_NAME_WINDOW))

    payload = json.loads((ff.tmp / directory / ("edited" + suffix)).read_text())
    assert payload["nodes"]["node_1"]["params"]["width"] == 73
    assert payload["node_pos"]["node_1"] == [210, 320]
    assert payload["connections"] == [list(c) for c in state.graph.connections]
    assert payload["metadata"]["projname"] == state.get_project_name() == "edited"
    assert not dpg.does_item_exist(name.PROJECT_NAME_WINDOW)


@pytest.mark.parametrize("is_subgraph, suffix, directory", [
    (False, ".ffg", "graphs"), (True, ".ffsg", "subgraphs"),
])
def test_save_existing_project_captures_later_widget_edits(project, ff, is_subgraph, suffix, directory):
    state.graph.is_subgraph = is_subgraph
    state.set_project_name("existing")
    save.on_save()
    dpg.set_value("node_1_width", 91)
    dpg.set_item_pos("node_1", [400, 250])
    save.on_save()

    payload = json.loads((ff.tmp / directory / ("existing" + suffix)).read_text())
    assert payload["nodes"]["node_1"]["params"]["width"] == 91
    assert payload["node_pos"]["node_1"] == [400, 250]
    assert not dpg.does_item_exist(name.PROJECT_NAME_WINDOW)


@pytest.mark.parametrize("is_subgraph, suffix", [(False, ".ffg"), (True, ".ffsg")])
def test_open_dialog_restores_editor_and_discards_old_widgets(project, ff, monkeypatch, is_subgraph, suffix):
    state.graph.is_subgraph = is_subgraph
    state.set_project_name("saved")
    dpg.set_value("node_1_width", 73)
    dpg.set_item_pos("node_1", [210, 320])
    save.on_save()
    state.graph.is_subgraph = not is_subgraph
    editor.spawn_node("crop")
    dpg.set_value("node_1_width", 999)
    state.set_project_name("other")
    monkeypatch.setattr(load, "get_graphs", lambda: [] if is_subgraph else ["saved.ffg"])
    monkeypatch.setattr(load, "get_subgraphs", lambda: ["saved.ffsg"] if is_subgraph else [])

    load.on_open()
    kind = "SubGraph" if is_subgraph else "Graph"
    dpg.set_value("select_project_type", kind)
    project.invoke("select_project_type", kind)
    assert dpg.get_value("select_project") == "saved" + suffix
    project.invoke("load_project_btn")

    assert state.get_project_name() == "saved"
    assert state.graph.is_subgraph is is_subgraph
    assert set(state.graph.nodes) == {"node_1", "node_2", "node_3"}
    assert dpg.get_value("node_1_width") == 73
    assert dpg.get_item_pos("node_1") == [210, 320]
    assert state.graph.next_node_id() == "node_4"
    assert not dpg.does_item_exist("node_4")
    assert not dpg.does_item_exist(load.LOAD_PROJECT_WINDOW.tag)


@pytest.mark.parametrize("choice", ["Save", "Don't Save"])
def test_new_project_confirmation_stops_server_and_clears_editor(project, ff, monkeypatch, choice):
    from gui.engine import server

    process = object()
    state.SERVER_PROCESS = process
    state.PORT = 9002
    state.set_project_name("previous")
    dpg.set_value("node_1_width", 73)
    kill = Mock()
    monkeypatch.setattr(server_backend, "kill_server", kill)

    save.on_new()
    project.invoke(project.find(choice, save.SAVE_PROJECT_CONFIRMATION_WINDOW.tag))

    path = ff.tmp / "graphs" / "previous.ffg"
    assert path.exists() is (choice == "Save")
    if choice == "Save":
        assert json.loads(path.read_text())["nodes"]["node_1"]["params"]["width"] == 73
    kill.assert_called_once_with(process)
    assert state.SERVER_PROCESS is None and state.PORT is None
    assert state.get_project_name() is None
    assert not state.graph.nodes and not state.graph.connections
    assert not state.node_pos and not state.graph.connections
    assert state.graph.next_node_id() == "node_1"
    assert not dpg.does_item_exist("node_1")
    assert not dpg.does_item_exist(save.SAVE_PROJECT_CONFIRMATION_WINDOW.tag)


def test_failed_save_before_new_keeps_project_and_server(project, monkeypatch):
    state.set_project_name("unsaved")
    process = object()
    state.SERVER_PROCESS = process
    state.PORT = 9002
    rebuild = Mock()
    stop = Mock()
    messages = Mock()
    monkeypatch.setattr(save, "rebuild_ui", rebuild)
    monkeypatch.setattr(save, "on_server_close", stop)
    monkeypatch.setattr(save, "log", messages)
    monkeypatch.setattr(project_backend, "save_graph", Mock(side_effect=OSError("disk full")))
    save.on_new()

    with pytest.raises(RuntimeError, match="OSError: disk full"):
        project.invoke(project.find("Save", save.SAVE_PROJECT_CONFIRMATION_WINDOW.tag))

    stop.assert_not_called()
    rebuild.assert_not_called()
    messages.assert_not_called()
    assert state.get_project_name() == "unsaved"
    assert state.SERVER_PROCESS is process and state.PORT == 9002
    assert len(state.graph.nodes) == 3
    assert dpg.does_item_exist(save.SAVE_PROJECT_CONFIRMATION_WINDOW.tag)


def test_open_missing_file_preserves_current_editor(project, monkeypatch):
    state.set_project_name("current")
    monkeypatch.setattr(load, "get_graphs", lambda: ["missing.ffg"])
    messages = Mock()
    monkeypatch.setattr(load, "log", messages)
    load.on_open()
    project.invoke("select_project_type", "Graph")
    with pytest.raises(RuntimeError, match="FileNotFoundError"):
        project.invoke("load_project_btn")

    assert state.get_project_name() == "current"
    assert len(state.graph.nodes) == 3
    assert dpg.does_item_exist("node_1")
    assert dpg.does_item_exist(load.LOAD_PROJECT_WINDOW.tag)
    messages.assert_not_called()



@pytest.mark.parametrize("kind", ["graph", "subgraph"])
@pytest.mark.parametrize("positions", [None, {"node_12": [120, 230]}])
def test_manager_open_uses_shared_session_and_editor_loading(project, ff, kind, positions):
    from importlib import import_module

    manager = import_module(f"gui.engine.managers.{kind}_manager")
    is_subgraph = kind == "subgraph"
    suffix = ".ffsg" if is_subgraph else ".ffg"
    directory = "subgraphs" if is_subgraph else "graphs"
    path = ff.tmp / directory / ("managed" + suffix)
    path.write_text(json.dumps({
        "metadata": {"projtype": "fireforge.subgraph" if is_subgraph else "fireforge.graph"},
        "nodes": {"node_12": {"type": "crop", "params": {"width": 81}}},
        "connections": [],
        "node_pos": positions,
    }))
    getattr(manager, f"on_load_{kind}_file")(None, None, path.name)
    assert state.project_name == "managed"
    assert state.graph.is_subgraph is is_subgraph
    assert state.node_pos == (positions or {})
    assert state.graph.next_node_id() == "node_13"
    assert set(state.graph.nodes) == {"node_12"}
    assert dpg.get_value("node_12_width") == 81
    assert not dpg.does_item_exist("node_1")
    editor.spawn_node("crop")
    assert "node_13" in state.graph.nodes
