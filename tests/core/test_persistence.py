import json
from pathlib import Path

import pytest

from fireforge.filesystem import save
from fireforge.filesystem.load import load_graph, get_node_pos
from fireforge.state import state


pytestmark = pytest.mark.core


@pytest.mark.parametrize("is_subgraph, suffix", [(False, ".ffg"), (True, ".ffsg")])
@pytest.mark.parametrize("with_suffix", [False, True])
def test_graph_round_trip_preserves_nodes_parameters_positions_and_connections(
        recon, ff, is_subgraph, suffix, with_suffix):
    state.set_project_name("round_trip")
    recon.is_subgraph = is_subgraph
    recon.add("crop", "crop")
    recon.nodes["crop"].width = 23
    positions = {"acq": [10.5, -20], "crop": [0, 7]}
    name = "round_trip" + (suffix if with_suffix else "")
    extension, directory = save.save_graph(recon, positions, name)
    path = Path(directory) / f"round_trip{suffix}"
    assert extension == suffix
    payload = json.loads(path.read_text())
    assert payload["metadata"] == {
        "projname": "round_trip", "projtype": "fireforge.subgraph" if is_subgraph else "fireforge.graph",
        "fireforge.version": ff.constants.VERSION,
    }
    loaded = load_graph(path)
    assert loaded.is_subgraph is is_subgraph
    assert loaded.connections == recon.connections
    assert set(loaded.nodes) == set(recon.nodes)
    assert loaded.nodes["crop"].width == 23
    assert get_node_pos(path) == positions


def test_save_requires_path(recon):
    with pytest.raises(ValueError, match="No Project Name"):
        save.save_graph(recon, {}, None)


def test_save_uses_basename_within_managed_directory(recon, ff):
    save.save_graph(recon, {}, str(ff.tmp / "elsewhere" / "example"))
    assert (ff.tmp / "graphs" / "example.ffg").exists()
    assert not (ff.tmp / "elsewhere").exists()


def test_serialization_failure_preserves_previous_graph(recon, ff):
    save.save_graph(recon, {}, "stable")
    path = ff.tmp / "graphs" / "stable.ffg"
    original = path.read_bytes()
    with pytest.raises(TypeError):
        save.save_graph(recon, {"rss": object()}, "stable")
    assert path.read_bytes() == original
    assert list(path.parent.glob("*.tmp")) == []


def test_replace_failure_cleans_temporary_save(recon, ff, monkeypatch):
    save.save_graph(recon, {}, "stable")
    path = ff.tmp / "graphs" / "stable.ffg"
    original = path.read_bytes()

    def fail_replace(*args):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(save.os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated disk failure"):
        save.save_graph(recon, {"changed": [1, 2]}, "stable")
    assert path.read_bytes() == original
    assert list(path.parent.glob("*.tmp")) == []


@pytest.mark.parametrize("name", ["", " ", ".", "..", "../manifest", "a/b", "a\\b", "C:manifest"])
def test_manifest_export_rejects_paths(ff, name):
    with pytest.raises(ValueError, match="filename, not a path"):
        save.save_manifest(str(ff.tmp), name)


@pytest.mark.parametrize("name, expected", [("export", "export.ffm"), ("export.ffm", "export.ffm"),
                                                (" export.FFM ", "export.FFM")])
def test_manifest_export(ff, name, expected):
    path = save.save_manifest(str(ff.tmp), name)
    assert Path(path).name == expected
    assert json.loads(Path(path).read_text())["name"] == ff.constants.DEF_MNAME


def test_named_manifest_cannot_be_saved_in_managed_directory(ff):
    with pytest.raises(ValueError, match="outside the managed manifest directory"):
        save.save_manifest(ff.constants.MANIFEST_DIR, "other")


@pytest.mark.parametrize("is_subgraph", [False, True])
def test_saving_excludes_gui_categories(recon, ff, is_subgraph):
    recon.is_subgraph = is_subgraph
    suffix, directory = save.save_graph(recon, {}, "example")
    path = Path(directory) / ("example" + suffix)
    legacy = json.loads(path.read_text())
    legacy["metadata"]["category"] = "Examples"
    path.write_text(json.dumps(legacy))
    save.save_graph(recon, {"updated": [1, 2]}, "example")
    payload = json.loads(path.read_text())
    assert "category" not in payload["metadata"]
    assert payload["node_pos"] == {"updated": [1, 2]}


def test_node_internal_attributes_are_excluded_from_saved_parameters(recon, ff):
    recon.add("crop", "crop")
    recon.nodes["crop"].set_param("width", 37)
    recon.nodes["crop"].runtime_cache = object()
    save.save_graph(recon, {}, "params_only")
    path = ff.tmp / "graphs" / "params_only.ffg"
    payload = json.loads(path.read_text())
    assert payload["nodes"]["crop"]["params"] == {"width": 37, "height": 512}
    loaded = load_graph(path)
    assert loaded.nodes["crop"].width == 37
    assert not hasattr(loaded.nodes["crop"], "runtime_cache")
