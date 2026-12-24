import json
import os
import sys
from pathlib import Path

import pytest

from fireforge.manifest import api, load


pytestmark = pytest.mark.core


@pytest.fixture
def custom_nodes(tmp_path):
    path = tmp_path / "custom_nodes.py"
    path.write_text(
        "from fireforge import Node, FireForgeOperation, Input, Output, Port, PortMap, ANY\n"
        "class CustomMagnitude(Node):\n"
        "    NAME = 'custom_magnitude'\n"
        "    INPUTS = PortMap(Port('array', ANY))\n"
        "    OUTPUTS = PortMap(Port('array', ANY))\n"
        "    OPERATION = FireForgeOperation(spec='builtins:abs', args=(Input('array'),), "
        "kwargs={}, targets=(Output('array'),))\n"
        "class OtherNode(Node):\n    NAME = 'other_custom'\n")
    return path


def test_empty_manifest_is_independent():
    first = api.empty_manifest("a")
    second = api.empty_manifest("b")
    first["registered_nodes"]["custom"] = "path"
    assert second == {"name": "b", "registered_nodes": {}, "registered_engines": {}, "pallete_positions": {}}


@pytest.mark.parametrize("name", ["", "other.ffm", "../manifest.ffm", None, " "])
def test_only_canonical_manifest_is_managed(name):
    with pytest.raises(ValueError):
        api.manifest_path(name)


def test_missing_manifest_without_create_is_read_only(ff):
    Path(api.manifest_path()).unlink()
    assert api.read_manifest(ff.constants.DEF_MNAME, create=False) == api.empty_manifest(ff.constants.DEF_MNAME)
    assert not Path(api.manifest_path()).exists()
    assert api.read_manifest(ff.constants.DEF_MNAME) == api.empty_manifest(ff.constants.DEF_MNAME)
    assert Path(api.manifest_path()).exists()


def test_init_does_not_replace_existing_manifest(ff):
    manifest = api.empty_manifest(ff.constants.DEF_MNAME)
    manifest["registered_nodes"]["kept"] = "example.py"
    api.write_manifest(ff.constants.DEF_MNAME, manifest)
    api.init_manifest()
    assert api.read_manifest(ff.constants.DEF_MNAME) == manifest


def test_legacy_manifest_gets_missing_fields(ff):
    Path(api.manifest_path()).write_text("{}")
    assert api.read_manifest(ff.constants.DEF_MNAME) == api.empty_manifest(ff.constants.DEF_MNAME)


@pytest.mark.parametrize("payload", [[], None, 3, "invalid"])
def test_non_object_manifest_is_rejected(ff, payload):
    Path(api.manifest_path()).write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="JSON object"):
        api.read_manifest(ff.constants.DEF_MNAME)


def test_get_manifest_returns_a_copy(ff):
    snapshot = api.get_manifest()
    snapshot["registered_nodes"]["changed"] = "somewhere"
    assert api.get_manifest()["registered_nodes"] == {}


def test_failed_manifest_write_preserves_old_file_and_cleans_temp(ff):
    original = Path(api.manifest_path()).read_bytes()
    with pytest.raises(TypeError):
        api.write_manifest(ff.constants.DEF_MNAME, {"invalid": object()})
    assert Path(api.manifest_path()).read_bytes() == original
    assert list(Path(ff.constants.MANIFEST_DIR).glob("*.tmp")) == []


def test_import_normalizes_name_without_executing_modules(ff, tmp_path):
    source = tmp_path / "external.ffm"
    source.write_text(json.dumps({"name": "external", "registered_nodes": {"x": "missing.py"}}))
    assert api.import_manifest(source) == api.manifest_path()
    assert api.get_manifest()["name"] == ff.constants.DEF_MNAME
    assert api.get_manifest()["registered_nodes"] == {"x": "missing.py"}


def test_register_discover_and_remove_custom_node_records(ff, custom_nodes):
    names = api.add_manifest_node_record(ff.constants.DEF_MNAME, custom_nodes)
    assert names == ("custom_magnitude", "other_custom")
    assert set(api.get_manifest()["registered_nodes"].values()) == {os.path.realpath(custom_nodes)}
    assert api.rmv_manifest_node_record(ff.constants.DEF_MNAME, "custom_magnitude") is True
    assert api.rmv_manifest_node_record(ff.constants.DEF_MNAME, "custom_magnitude") is False


def test_palette_registration_is_idempotent_and_accepts_classes(ff, custom_nodes):
    node = load.discover_nodes(custom_nodes)["custom_magnitude"]
    api.add_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", node)
    api.add_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", "custom_magnitude")
    assert api.get_manifest()["pallete_positions"] == {"Custom": ["custom_magnitude"]}
    assert api.rmv_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", node) is True
    assert api.rmv_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", node) is False
    assert api.rmv_manifest_pallete_record(ff.constants.DEF_MNAME, "Missing", node) is False


@pytest.mark.parametrize("section", ["", " ", None, 1])
def test_invalid_palette_section(ff, section):
    with pytest.raises(ValueError, match="section name"):
        api.add_manifest_pallete_record(ff.constants.DEF_MNAME, section, "crop")


def test_discovery_ignores_imported_and_base_classes(custom_nodes):
    assert set(load.discover_nodes(custom_nodes)) == {"custom_magnitude", "other_custom"}


def test_duplicate_node_names_are_rejected(tmp_path):
    path = tmp_path / "duplicates.py"
    path.write_text("class A:\n    NAME = 'same'\nclass B:\n    NAME = 'same'\n")
    with pytest.raises(ValueError, match="defined more than once"):
        load.discover_nodes(path)


def test_module_import_failure_restores_previous_module(tmp_path, monkeypatch):
    path = tmp_path / "broken.py"
    path.write_text("raise RuntimeError('broken import')")
    name = load.module_name(os.path.realpath(path))
    sentinel = object()
    monkeypatch.setitem(sys.modules, name, sentinel)
    with pytest.raises(RuntimeError, match="broken import"):
        load.load_module(path)
    assert sys.modules[name] is sentinel


def test_load_missing_module(tmp_path):
    with pytest.raises(FileNotFoundError, match="not found"):
        load.load_module(tmp_path / "missing.py")


@pytest.mark.parametrize("records", [{"": "x.py"}, {"x": ""}, {"x": None}])
def test_invalid_registered_node_records(records):
    with pytest.raises(ValueError):
        load.load_nodes(records)


def test_load_nodes_resolves_relative_paths_and_imports_once(custom_nodes, monkeypatch):
    calls = []
    original = load.discover_nodes

    def discover(path):
        calls.append(path)
        return original(path)

    monkeypatch.setattr(load, "discover_nodes", discover)
    loaded = load.load_nodes({"custom_magnitude": custom_nodes.name, "other_custom": custom_nodes.name},
                             base_dir=str(custom_nodes.parent))
    assert set(loaded) == {"custom_magnitude", "other_custom"}
    assert len(calls) == 1


def test_unknown_node_in_module_reports_available_names(custom_nodes):
    with pytest.raises(ValueError, match="available node names: custom_magnitude, other_custom"):
        load.load_nodes({"missing": str(custom_nodes)})


def test_invalid_palette_does_not_partially_mutate_runtime(ff, custom_nodes):
    api.add_manifest_node_record(ff.constants.DEF_MNAME, custom_nodes)
    api.add_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", "missing")
    registry, palette = {"existing": object()}, {"Existing": []}
    original = dict(registry)
    with pytest.raises(ValueError, match="unregistered node"):
        load.load_manifest(registry=registry, pallete=palette)
    assert registry == original
    assert palette == {"Existing": []}


def test_manifest_load_populates_registry_and_palette_once(ff, custom_nodes):
    api.add_manifest_node_record(ff.constants.DEF_MNAME, custom_nodes)
    api.add_manifest_pallete_record(ff.constants.DEF_MNAME, "Custom", "custom_magnitude")
    registry, palette = {}, {}
    load.load_manifest(registry=registry, pallete=palette)
    load.load_manifest(registry=registry, pallete=palette)
    assert set(registry) == {"custom_magnitude", "other_custom"}
    assert palette == {"Custom": [{"label": "CustomMagnitude", "u": "custom_magnitude"}]}


def test_export_downloads_a_copy_and_the_original_cannot_be_deleted(connection, ff, monkeypatch):
    from fireforge.api import transport
    from fireforge.api.client import manifest

    source = ff.tmp / "manifests" / ff.constants.DEF_MNAME
    original = source.read_bytes()
    operations = []
    send = transport.sender

    def request(operation, arguments):
        operations.append(operation)
        return send(operation, arguments)

    monkeypatch.setattr(transport, "sender", request)
    target = ff.tmp / "client"
    target.mkdir()
    saved = manifest.export_manifest(target, "export")
    assert operations == ["file.read"]
    assert Path(saved["path"]).read_bytes() == original == source.read_bytes()
    with pytest.raises(Exception, match="manifest"):
        send("file.delete", {"root": "manifests", "path": source.name})
    assert source.read_bytes() == original
