from pathlib import Path
from unittest.mock import Mock

import pytest

from fireforge.api.client import file, graph, project
from fireforge.filesystem import load, save
from fireforge.graph.graph import Graph
from fireforge.state import state, state_manager


pytestmark = pytest.mark.core


@pytest.mark.parametrize("is_subgraph", [False, True])
def test_actual_project_path_follows_open_save_rename_and_new(connection, ff, is_subgraph):
    project.new("stored", is_subgraph)
    graph.add_node("crop", "crop", {"width": 73})
    assert graph.read()["path"] is None
    assert not graph.read()["saved"]
    saved = project.save()
    original = Path(saved["path"])
    assert state.project_path == str(original)
    assert graph.read()["path"] == str(original)
    assert graph.read()["saved"]

    external = original.parent / ("another" + original.suffix)
    external.write_bytes(original.read_bytes())
    project.open(path=external.name, is_subgraph=is_subgraph)
    assert graph.read()["path"] == str(external)
    assert state.project_path == str(external)
    graph.replace({"other": {"type": "crop"}})
    assert graph.read()["path"] == str(external)
    project.configure()
    project.configure(name=external.stem, is_subgraph=is_subgraph)
    assert graph.read()["path"] == str(external)

    saved = project.save()
    managed = Path(saved["path"])
    assert managed.parent == original.parent
    assert managed.name == external.name
    assert state.project_path == str(managed)
    renamed = file.rename_file("subgraphs" if is_subgraph else "graphs", managed.name,
                               "renamed" + managed.suffix)
    assert graph.read()["path"] == renamed["path"]
    assert graph.read()["name"] == "renamed"
    project.new("renamed", is_subgraph)
    assert graph.read()["path"] is None
    assert not graph.read()["saved"]


def test_failed_open_and_save_preserve_active_project_path(connection, ff, monkeypatch):
    project.new("original")
    graph.add_node("crop", "crop")
    original = Path(project.save()["path"])
    contents = original.read_bytes()
    before = graph.read()
    broken = original.parent / "broken.ffg"
    broken.write_text("invalid JSON")
    with pytest.raises(RuntimeError):
        project.open(path=broken.name)
    assert graph.read() == before

    def fail_replace(*args):
        raise OSError("disk full")
    monkeypatch.setattr(save.os, "replace", fail_replace)
    with pytest.raises(RuntimeError, match="disk full"):
        project.save("replacement")
    assert graph.read() == before
    assert state.project_path == str(original)
    assert original.read_bytes() == contents
    assert not (original.parent / "replacement.ffg").exists()
    assert not list(original.parent.glob("*.tmp"))


def test_renaming_another_file_does_not_change_active_project_path(connection, ff):
    project.new("same")
    managed = Path(project.save()["path"])
    external = managed.parent / "another.ffg"
    external.write_bytes(managed.read_bytes())
    project.open(path=external.name)
    file.rename_file("graphs", managed.name, "other.ffg")
    assert graph.read()["name"] == "another"
    assert graph.read()["path"] == str(external)


@pytest.mark.parametrize("options", [{"name": "renamed"}, {"is_subgraph": True}])
def test_configuring_a_new_project_destination_clears_active_path(connection, options):
    project.new("original")
    project.save()
    project.configure(**options)
    assert graph.read()["path"] is None
    assert not graph.read()["saved"]


def test_core_lifecycle_owns_path_without_handler_bookkeeping(connection):
    project.new("stored")
    graph.add_node("crop", "crop")
    saved = project.save()
    state_manager.set_project(Graph())
    assert state.project_path is None
    load.open_project(saved["path"])
    assert state.project_path == saved["path"]
    save.save_graph(state.graph, state.node_pos, "direct")
    direct = str(Path(saved["path"]).with_name("direct.ffg"))
    assert state.project_path == direct
    save.save_graph(Graph(), {}, "unrelated")
    assert state.project_path == direct
    state_manager.set_project_name("renamed")
    assert state.project_path is None


def test_relative_project_path_is_passed_with_managed_type(monkeypatch):
    from gui.filesystem import load
    opener = Mock(return_value={"is_subgraph": False})
    monkeypatch.setattr(load.project_api, "open", opener)
    monkeypatch.setattr(load, "flush_internal_node_registry", Mock())
    monkeypatch.setattr(load, "rebuild_ui", Mock())
    monkeypatch.setattr(load, "log", Mock())
    load.open_project("project.ffg")
    opener.assert_called_once_with(path="project.ffg", is_subgraph=False)
