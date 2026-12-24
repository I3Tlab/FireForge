import json
from base64 import b64decode
from pathlib import Path

import numpy as np
import pytest

from fireforge.api import client as api
from fireforge.api import dispatch, handlers
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.core


def test_file_operations_share_metadata_and_preserve_bytes(ff):
    source = Path(ff.constants.INPUT_DATA_PATH) / "source.bin"
    source.write_bytes(b"\x00\xff\noriginal bytes")
    entry = dispatch("file.stat", {"root": "input", "path": source.name})
    assert dispatch("file.list", {"root": "input"}) == [entry]
    assert set(entry) == {"name", "path", "size", "modified", "is_dir", "metadata"}
    assert b64decode(dispatch("file.read", {"root": "input", "path": source.name})) == source.read_bytes()
    copied = dispatch("file.copy", {"root": "input", "path": source.name,
                                   "destination_root": "output", "destination": "copy.bin"})
    assert Path(copied["path"]).read_bytes() == source.read_bytes()
    renamed = dispatch("file.rename", {"root": "output", "path": "copy.bin", "new_path": "renamed.bin"})
    assert renamed["name"] == "renamed.bin"
    dispatch("file.delete", {"root": "output", "path": "renamed.bin"})
    assert dispatch("file.list", {"root": "output"}) == []


def test_captures_can_be_listed_read_inspected_and_deleted(ff):
    dispatch("project.new", {"name": "captured"})
    dispatch("graph.node.add", {"node_id": "source", "node_type": "input_recon"})
    folder = Path(ff.constants.DEBUG_DIR) / "capture"
    folder.mkdir()
    path = folder / "source_kspace.npy"
    np.save(path, np.ones((2, 8, 8), dtype=np.complex64) * 2j)
    assert [entry["path"] for entry in dispatch("file.list", {"root": "captures"})] == [str(folder)]
    assert api.diagnostics.list_capture_files("capture", request=dispatch) == [str(path)]
    assert b64decode(dispatch("file.read", {"root": "captures", "path": f"capture/{path.name}"})) == path.read_bytes()
    records = dispatch("capture.inspect", {"name": "capture"})
    json.dumps(records)
    assert records[0]["shape"] == (2, 8, 8)
    dispatch("file.delete", {"root": "captures", "path": "capture", "recursive": True})
    assert not folder.exists()


def test_subgraph_file_rename_and_delete_refresh_registration(subgraph):
    dispatch("project.new", {"name": "reusable", "is_subgraph": True})
    dispatch("graph.replace", {"nodes": {nid: {"type": node.NAME, "parameters": node.get_params()}
                                         for nid, node in subgraph.nodes.items()},
                               "connections": subgraph.connections})
    result = dispatch("project.compile", {"class_name": "Reusable"})
    assert "reusable" in REGISTRY
    renamed = dispatch("file.rename", {"root": "subgraph_modules", "path": "reusable.py", "new_path": "renamed.py"})
    assert Path(renamed["path"]).is_file()
    assert not Path(result["node_path"]).exists()
    assert "reusable" in REGISTRY
    dispatch("file.delete", {"root": "subgraph_modules", "path": "renamed.py"})
    assert "reusable" not in REGISTRY
